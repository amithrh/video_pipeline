"""Pipeline orchestrator — runs all stages in sequence with retry logic.

Stage order:
0. Research — what works for this theme/channel
1. Script — generate → cross-review (text)
2. Visual Bible — generate → cross-review (text)
3. Cinematography — generate → cross-review (text)
4. Audio — TTS → cross-review (multimodal: Gemini listens)
5. Visuals — generate → cross-review (multimodal: Gemini watches)
6. Assembly — FFmpeg → cross-review (multimodal: Gemini watches final)
7. Export — platform-specific outputs
"""

from __future__ import annotations

import json
from datetime import datetime

from video_pipeline.channels import get_channel_profile
from video_pipeline.cost import format_cost_summary
from video_pipeline.log import get_logger, setup_logging
from video_pipeline.models import Channel, EpisodeState, PipelineRun, PipelineStatus, StageStatus
from video_pipeline.prompts.templates import get_review_rubric
from video_pipeline.providers.base import LLMProvider, TTSProvider, VideoProvider, ImageProvider
from video_pipeline.providers.registry import get_llm, get_tts, get_video, get_image
from video_pipeline.providers.dry import DryLLMProvider, DryTTSProvider, DryVideoProvider, DryImageProvider
from video_pipeline.settings import get_settings
from video_pipeline.state import save_run
from video_pipeline.stages.research import run_research
from video_pipeline.stages.script import generate_script
from video_pipeline.stages.visual_bible import generate_visual_bible
from video_pipeline.stages.cinematography import generate_cinematography
from video_pipeline.stages.audio import generate_audio
from video_pipeline.stages.visuals import generate_visuals
from video_pipeline.stages.assembler import assemble
from video_pipeline.stages.exporter import run_export
from video_pipeline.stages.cross_reviewer import cross_review

log = get_logger(__name__)


class PipelineOrchestrator:
    def __init__(
        self,
        channel: Channel,
        theme: str,
        dry_run: bool = False,
        script_only: bool = False,
        series_id: str | None = None,
        verbose: bool = False,
    ):
        self.settings = get_settings()
        self.dry_run = dry_run
        self.script_only = script_only
        self.verbose = verbose

        self.run = PipelineRun(
            channel=channel,
            theme=theme,
            dry_run=dry_run,
            series_id=series_id,
        )

        # Set up providers
        if dry_run:
            self.generator: LLMProvider = DryLLMProvider()
            self.reviewer: LLMProvider = DryLLMProvider()
            self.tts: TTSProvider = DryTTSProvider()
            self.video: VideoProvider = DryVideoProvider()
            self.image: ImageProvider = DryImageProvider()
        else:
            self.generator = get_llm(role="generator")
            self.reviewer = get_llm(role="reviewer")
            self.tts = get_tts()
            self.video = get_video()
            self.image = get_image()

    async def execute(self) -> PipelineRun:
        """Run the full pipeline."""
        setup_logging(self.settings.logs_dir, verbose=self.verbose)
        self.run.status = PipelineStatus.RUNNING
        profile = get_channel_profile(self.run.channel)

        log.info(f"Pipeline started: {self.run.run_id}")
        log.info(f"Channel: {profile.display_name} | Theme: {self.run.theme}")
        if self.dry_run:
            log.info("MODE: DRY RUN (no API calls)")
        if self.script_only:
            log.info("MODE: SCRIPT ONLY")
        if self.run.series_id:
            log.info(f"SERIES: {self.run.series_id}")

        try:
            # Stage 0: Research
            await self._run_with_retry("research", self._stage_research)

            # Stage 1: Script → cross-review
            await self._run_with_retry("script", self._stage_script)

            # Persist series episode if this is a series run
            if self.run.series_id and self.run.script:
                self._persist_series_episode()

            if self.script_only:
                self.run.status = PipelineStatus.COMPLETED
                log.info("Script-only mode — stopping after script generation")
                save_run(self.run)
                return self.run

            # Stage 2: Visual Bible → cross-review
            await self._run_with_retry("visual_bible", self._stage_visual_bible)

            # Persist visual bible back to series for cross-episode consistency
            if self.run.series_id and self.run.visual_bible:
                self._update_series_visual_bible()

            # Stage 3: Cinematography → cross-review
            await self._run_with_retry("cinematography", self._stage_cinematography)

            # Stage 4: Audio → multimodal review (Gemini listens)
            await self._run_with_retry("audio", self._stage_audio)

            # Stage 5: Visuals → multimodal review (Gemini sees)
            await self._run_with_retry("visuals", self._stage_visuals)

            # Stage 6: Assembly → multimodal review (Gemini watches final)
            await self._run_with_retry("assembly", self._stage_assembly)

            # Stage 7: Export
            await self._run_with_retry("export", self._stage_export)

            self.run.status = PipelineStatus.COMPLETED
            log.info(f"Pipeline completed: {self.run.run_id}")
            log.info(format_cost_summary(self.run))

        except Exception as e:
            self.run.status = PipelineStatus.FAILED
            log.error(f"Pipeline failed: {e}")
            raise
        finally:
            save_run(self.run)

        return self.run

    async def _run_with_retry(self, stage_name: str, stage_fn, max_retries: int | None = None):
        """Run a stage with retry logic."""
        retries = max_retries or self.settings.max_retries
        stage = self.run.get_stage(stage_name)

        for attempt in range(retries + 1):
            try:
                # Clear stale error/status from previous attempt
                stage.error = None
                stage.started_at = datetime.utcnow()
                await stage_fn()
                stage.completed_at = datetime.utcnow()

                if stage.status == StageStatus.PASSED:
                    save_run(self.run)
                    return
                elif stage.status == StageStatus.FAILED and attempt < retries:
                    log.info(f"[{stage_name}] Retrying (attempt {attempt + 2}/{retries + 1})...")
                    continue
                elif stage.status == StageStatus.FAILED:
                    raise RuntimeError(
                        f"Stage '{stage_name}' failed after {retries + 1} attempts. "
                        f"Last review: {stage.review.feedback if stage.review else 'N/A'}"
                    )
            except RuntimeError:
                raise
            except Exception as e:
                stage.error = str(e)
                stage.status = StageStatus.FAILED
                if attempt < retries:
                    log.warning(f"[{stage_name}] Error: {e}, retrying...")
                    continue
                raise

    # ── Stage implementations ────────────────────────────────────────

    async def _stage_research(self):
        await run_research(self.run, self.generator)

    async def _stage_script(self):
        stage = self.run.get_stage("script")
        feedback = ""
        if stage.review and not stage.review.passed:
            feedback = stage.review.feedback + "\n" + "\n".join(stage.review.suggestions)
        await generate_script(self.run, self.generator, self.reviewer, feedback=feedback)

    async def _stage_visual_bible(self):
        stage = self.run.get_stage("visual_bible")
        feedback = ""
        if stage.review and not stage.review.passed:
            feedback = stage.review.feedback + "\n" + "\n".join(stage.review.suggestions)
        await generate_visual_bible(self.run, self.generator, feedback=feedback)

        # Cross-review the visual bible
        if self.run.visual_bible:
            profile = get_channel_profile(self.run.channel)
            bible_json = self.run.visual_bible.model_dump_json(indent=2)
            review = await cross_review(
                run=self.run,
                reviewer=self.reviewer,
                stage_name="visual_bible",
                content=bible_json,
                rubric=get_review_rubric("visual_bible", self.run.channel),
                threshold=profile.script_threshold,
            )
            stage.review = review
            if not review.passed:
                stage.status = StageStatus.FAILED

    async def _stage_cinematography(self):
        stage = self.run.get_stage("cinematography")
        feedback = ""
        if stage.review and not stage.review.passed:
            feedback = stage.review.feedback + "\n" + "\n".join(stage.review.suggestions)
        await generate_cinematography(self.run, self.generator, feedback=feedback)

        # Cross-review the cinematography plan
        if self.run.cinematography:
            profile = get_channel_profile(self.run.channel)
            cine_json = self.run.cinematography.model_dump_json(indent=2)
            review = await cross_review(
                run=self.run,
                reviewer=self.reviewer,
                stage_name="cinematography",
                content=cine_json,
                rubric=get_review_rubric("cinematography", self.run.channel),
                threshold=profile.script_threshold,
            )
            stage.review = review
            if not review.passed:
                stage.status = StageStatus.FAILED

    async def _stage_audio(self):
        await generate_audio(self.run, self.tts)

        # Multimodal review — send audio files to Gemini
        stage = self.run.get_stage("audio")
        if self.run.audio and self.run.audio.segments:
            profile = get_channel_profile(self.run.channel)
            audio_files = [seg.file_path for seg in self.run.audio.segments]
            narration_text = "\n".join(
                f"Scene {seg.scene_number} ({seg.duration_seconds:.1f}s): "
                + (next((s.narration for s in self.run.script.scenes if s.scene_number == seg.scene_number), "") if self.run.script else "")
                for seg in self.run.audio.segments
            )
            review = await cross_review(
                run=self.run,
                reviewer=self.reviewer,
                stage_name="audio",
                content=f"Audio narration for '{self.run.theme}':\n{narration_text}",
                rubric=get_review_rubric("audio", self.run.channel),
                threshold=profile.audio_threshold,
                files=audio_files,
                criterion_floors=profile.audio_criterion_floors or None,
            )
            stage.review = review
            if not review.passed:
                stage.status = StageStatus.FAILED

    async def _stage_visuals(self):
        await generate_visuals(self.run, self.video, self.image)

        # Multimodal review — send visual assets to Gemini
        stage = self.run.get_stage("visuals")
        if self.run.visuals and self.run.visuals.assets:
            profile = get_channel_profile(self.run.channel)
            visual_files = [asset.file_path for asset in self.run.visuals.assets]
            visual_desc = "\n".join(
                f"Scene {a.scene_number} ({a.asset_type}, {a.duration_seconds:.1f}s): {a.prompt_used[:150]}..."
                for a in self.run.visuals.assets
            )
            review = await cross_review(
                run=self.run,
                reviewer=self.reviewer,
                stage_name="visuals",
                content=f"Visual assets for '{self.run.theme}':\n{visual_desc}",
                rubric=get_review_rubric("visuals", self.run.channel),
                threshold=profile.visual_threshold,
                files=visual_files,
                criterion_floors=profile.visual_criterion_floors or None,
            )
            stage.review = review
            if not review.passed:
                stage.status = StageStatus.FAILED

    async def _stage_assembly(self):
        await assemble(self.run, dry_run=self.dry_run)

        # Multimodal review — send assembled video to Gemini
        stage = self.run.get_stage("assembly")
        if self.run.assembly and self.run.assembly.output_path:
            profile = get_channel_profile(self.run.channel)
            assembly_desc = (
                f"Assembled video: {self.run.assembly.duration_seconds:.1f}s, "
                f"{self.run.assembly.resolution}, {self.run.assembly.fps}fps"
            )
            if self.run.script:
                assembly_desc += f"\nTitle: {self.run.script.title}\nHook: {self.run.script.hook}"
            review = await cross_review(
                run=self.run,
                reviewer=self.reviewer,
                stage_name="assembly",
                content=assembly_desc,
                rubric=get_review_rubric("assembly", self.run.channel),
                threshold=profile.visual_threshold,
                files=[self.run.assembly.output_path],
                criterion_floors=profile.assembly_criterion_floors or None,
            )
            stage.review = review
            if not review.passed:
                stage.status = StageStatus.FAILED

    async def _stage_export(self):
        await run_export(self.run, self.generator, dry_run=self.dry_run)

    # ── Series persistence helpers ────────────────────────────────────

    def _persist_series_episode(self):
        """Create or update SeriesState with the current episode."""
        from video_pipeline.series import load_series, create_series, add_episode, save_series
        from video_pipeline.models import SeriesGenre

        try:
            series = load_series(self.run.series_id)
        except FileNotFoundError:
            # First episode — create the series
            series = create_series(
                title=self.run.theme,
                genre=SeriesGenre.THRILLER,
                premise=self.run.theme,
            )
            # Override the auto-generated ID with the requested one
            series.series_id = self.run.series_id
            save_series(series)
            log.info(f"Created new series: {self.run.series_id}")

        script = self.run.script
        episode = EpisodeState(
            episode_number=series.next_episode_number,
            run_id=self.run.run_id,
            title=script.title,
            synopsis=script.hook,
            cliffhanger=script.scenes[-1].narration[:200] if script.scenes else "",
            characters_introduced=[
                name for scene in script.scenes
                for name in scene.characters_present
            ],
        )
        add_episode(series, episode)
        log.info(f"Persisted episode {episode.episode_number} to series {self.run.series_id}")

    def _update_series_visual_bible(self):
        """Persist the visual bible back to the series for cross-episode consistency."""
        from video_pipeline.series import load_series, save_series

        try:
            series = load_series(self.run.series_id)
            # Only update if this is episode 1 (lock the bible) or if bible was empty
            if not series.visual_bible.characters or series.next_episode_number <= 2:
                series.visual_bible = self.run.visual_bible
                save_series(series)
                log.info(f"Updated series visual bible ({len(self.run.visual_bible.characters)} characters)")
        except FileNotFoundError:
            pass  # Series will be created after script stage
