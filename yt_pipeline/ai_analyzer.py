"""Multimodal Gemini video understanding, quality scoring, and deep video-specific SEO.

Features:
  - Direct Gemini REST API (zero deprecated SDK dependencies, fast CI installs)
  - Auto model discovery with bounded single-step fallback on quota exhaustion
  - Supports storyboard+keyframes+audio inline mode AND optional Gemini Files API
    video upload (with guaranteed remote file cleanup in finally)
  - Strict programmatic Anti-Generic SEO Validator with 1-shot automatic repair
  - Verified YouTube chapter timestamps grounded in actual video duration
  - Semantic embedding generation (optional Gemini embedding API + local fallback)
"""

from __future__ import annotations

import base64
import json
import re
import time
from pathlib import Path
from typing import Any, Protocol

import requests

from yt_pipeline.config import PipelineConfig
from yt_pipeline.deduplicator import build_local_semantic_embedding, tokenize
from yt_pipeline.models import (
    YOUTUBE_CATEGORIES,
    ChapterMarker,
    MultimodalAnalysis,
    SEOMetadata,
    TechnicalQualityReport,
)
from yt_pipeline.retry import (
    PipelineAPIError,
    QuotaExhaustedError,
    QuotaTracker,
    describe_error,
    retry_with_backoff,
)
from yt_pipeline.security import redact_secrets

DEFAULT_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-flash-latest",
)

GENERIC_SEO_CLICHES: tuple[str, ...] = (
    "welcome to my channel",
    "welcome back to my channel",
    "in this video we talk about everything",
    "in this video we explore everything",
    "in this video we will discuss everything",
    "best video ever",
    "must watch video",
    "you won't believe what happens",
    "check out this awesome video",
    "thanks for watching this amazing video",
    "watch till the end to find out",
    "don't forget to like comment and subscribe for more amazing",
)

GENERIC_FILLER_TAGS: frozenset[str] = frozenset(
    {
        "video", "youtube", "viral", "trending", "fyp", "subscribe", "like",
        "awesome", "amazing", "best", "new", "watch", "mustwatch", "content",
    }
)

_TIMESTAMP_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})$")
_VALID_YOUTUBE_CATEGORY_IDS: frozenset[str] = frozenset(YOUTUBE_CATEGORIES.values())


class GeminiAPIError(PipelineAPIError):
    """Non-quota Gemini API failure."""


class VideoAnalyzerProtocol(Protocol):
    """Interface implemented by GeminiVideoAnalyzer and mock/simulation analyzers."""

    def analyze(
        self,
        *,
        video_path: Path,
        filename: str,
        tech_report: TechnicalQualityReport,
        recent_topics: list[str],
    ) -> MultimodalAnalysis: ...


def parse_timestamp_to_seconds(ts: str) -> int | None:
    match = _TIMESTAMP_RE.match((ts or "").strip())
    if not match:
        return None
    h_str, m_str, s_str = match.groups()
    hours = int(h_str) if h_str is not None else 0
    minutes = int(m_str)
    seconds = int(s_str)
    if seconds >= 60 or (h_str is not None and minutes >= 60):
        return None
    return hours * 3600 + minutes * 60 + seconds


def format_chapter_timestamp(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def resolve_youtube_category_id(category_id: str, category_name: str, fallback: str = "27") -> str:
    cleaned_id = str(category_id or "").strip()
    if cleaned_id in _VALID_YOUTUBE_CATEGORY_IDS:
        return cleaned_id
    lowered = (category_name or "").lower()
    for key, cid in YOUTUBE_CATEGORIES.items():
        if key in lowered:
            return cid
    return fallback if fallback in _VALID_YOUTUBE_CATEGORY_IDS else "27"


def clean_youtube_tags(raw_tags: list[str], *, max_tags: int = 15, max_total_chars: int = 480) -> list[str]:
    """Deduplicate, strip generic junk tags, and enforce YouTube's 500-char aggregate limit."""
    cleaned: list[str] = []
    seen: set[str] = set()
    total_chars = 0
    for item in raw_tags:
        tag = re.sub(r"\s+", " ", str(item or "").strip().lstrip("#"))[:45]
        low = tag.lower()
        if not tag or len(tag) < 2 or low in seen or low in GENERIC_FILLER_TAGS:
            continue
        cost = len(tag) + (1 if cleaned else 0)
        if total_chars + cost > max_total_chars:
            continue
        seen.add(low)
        cleaned.append(tag)
        total_chars += cost
        if len(cleaned) >= max_tags:
            break
    return cleaned


def validate_seo_specificity(
    seo: SEOMetadata,
    *,
    filename: str,
    duration_sec: float,
    canonical_topic: str,
    keywords: list[str],
    observed_moments: list[str],
) -> list[str]:
    """Programmatic Anti-Generic SEO Guard. Returns a list of defects (empty == valid)."""
    defects: list[str] = []
    title = (seo.title or "").strip()
    desc = (seo.description or "").strip()

    # 1. Title sanity & anti-filename/anti-spam checks
    if len(title) < 15:
        defects.append("Title is too short (< 15 chars); write a specific, compelling title.")
    elif len(title) > 100:
        defects.append("Title exceeds YouTube's 100-character hard limit.")

    stem_clean = re.sub(r"[^a-z0-9]+", "", Path(filename).stem.lower())
    title_clean = re.sub(r"[^a-z0-9]+", "", title.lower())
    if stem_clean and title_clean and title_clean == stem_clean:
        defects.append("Title merely repeats the raw filename instead of describing video content.")

    alpha_chars = [c for c in title if c.isalpha()]
    if len(alpha_chars) >= 12:
        upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)
        if upper_ratio > 0.65:
            defects.append("Title uses excessive ALL-CAPS spam formatting.")

    # 2. Anti-generic cliché detection
    combined_lower = f"{title}\n{desc}".lower()
    for cliche in GENERIC_SEO_CLICHES:
        if cliche in combined_lower:
            defects.append(f"Detected generic filler SEO cliché: {cliche!r}.")

    # 3. Description substance & concrete grounding in video evidence
    if len(desc) < 120:
        defects.append("Description is too thin (< 120 chars); include concrete takeaways from the video.")

    grounding_pool = set(
        tokenize(" ".join([canonical_topic] + list(keywords) + list(observed_moments)))
    )
    seo_tokens = set(tokenize(f"{title} {desc}"))
    if grounding_pool:
        shared = grounding_pool & seo_tokens
        min_required = 2 if len(grounding_pool) >= 2 else 1
        if len(shared) < min_required:
            defects.append(
                "SEO title/description lacks concrete terms grounded in the actual video content."
            )

    # 4. Tags check
    if len(seo.tags) < 3:
        defects.append("Need at least 3 specific, non-generic SEO tags.")

    # 5. Chapter timestamp validation
    if seo.chapters:
        prev_sec = -1
        for idx, ch in enumerate(seo.chapters):
            sec = parse_timestamp_to_seconds(ch.timestamp)
            if sec is None:
                defects.append(f"Invalid chapter timestamp format: {ch.timestamp!r}.")
                continue
            if idx == 0 and sec != 0:
                defects.append("First YouTube chapter must start at 00:00.")
            if sec <= prev_sec:
                defects.append("Chapter timestamps must be strictly increasing.")
            if duration_sec > 0 and sec >= int(duration_sec):
                defects.append(
                    f"Chapter timestamp {ch.timestamp} exceeds video duration ({int(duration_sec)}s)."
                )
            if len(ch.title.strip()) < 3:
                defects.append(f"Chapter title at {ch.timestamp} is too short.")
            prev_sec = sec
        if len(seo.chapters) == 1:
            defects.append("YouTube requires at least 3 chapters (or none) for chapter bars; single chapter provided.")
    elif duration_sec >= 90.0:
        defects.append(
            f"Video is {int(duration_sec)}s long (>= 90s) and should include grounded chapter timestamps starting at 00:00."
        )

    return defects


def ensure_chapters_in_description(seo: SEOMetadata) -> None:
    """Embed verified Chapters block in description if valid chapters exist and are missing."""
    if len(seo.chapters) < 2:
        return
    if "00:00" in seo.description:
        return
    lines = ["", "Chapters:"]
    for ch in seo.chapters:
        sec = parse_timestamp_to_seconds(ch.timestamp)
        ts_clean = format_chapter_timestamp(sec) if sec is not None else ch.timestamp
        lines.append(f"{ts_clean} {ch.title.strip()}")
    seo.description = (seo.description.rstrip() + "\n" + "\n".join(lines)).strip()[:5000]


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", text, re.DOTALL)
        if brace:
            text = brace.group(0)
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from Gemini.")
    return parsed


def _inline_media_part(path: Path, mime_type: str) -> dict[str, Any]:
    return {
        "inlineData": {
            "mimeType": mime_type,
            "data": base64.b64encode(path.read_bytes()).decode("ascii"),
        }
    }


class GeminiRestClient:
    """Thin, quota-aware Gemini REST API client with auto model discovery."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "auto",
        api_base: str = "https://generativelanguage.googleapis.com",
        api_version: str = "v1beta",
        max_model_attempts: int = 3,
        quota_tracker: QuotaTracker | None = None,
        request_timeout: int = 180,
        max_retries: int = 4,
        key_pool: "KeyPool | None" = None,
        role: str = "analyze",
    ) -> None:
        if not api_key.strip() and key_pool is None:
            raise ValueError("GEMINI_API_KEY is required for live Gemini analysis.")
        self.api_key = api_key.strip()
        # Multi-key rotation: when a pool is present the active key is swapped
        # transparently on every quota exhaustion instead of failing the run.
        self.key_pool = key_pool
        self.role = role
        if key_pool is not None:
            try:
                self.api_key = key_pool.next_key(role)
            except KeyPoolExhausted:
                # All keys already burned before the first call.
                self.api_key = "" 
        self.requested_model = (model or "auto").strip()
        self.model = "" if self.requested_model == "auto" else self.requested_model
        self.api_base = api_base.rstrip("/")
        self.api_version = api_version.strip("/")
        self.max_model_attempts = max(1, max_model_attempts)
        self.quota_tracker = quota_tracker or QuotaTracker()
        self.request_timeout = max(5, int(request_timeout))
        self.max_retries = max(1, int(max_retries))
        self.session = requests.Session()
        self.session.headers.update(
            {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        )

    def _rotate_key(self, reason: str) -> bool:
        """Burn the current key and switch to the next healthy one.

        Returns ``False`` when the pool is empty (single-key mode), so the caller
        can fall back to the legacy behaviour.
        """
        if self.key_pool is None:
            return False
        if self.api_key:
            self.key_pool.burn(self.api_key, reason=reason)
        try:
            self.api_key = self.key_pool.next_key(self.role)
        except KeyPoolExhausted:
            return False
        self.session.headers["x-goog-api-key"] = self.api_key
        print(f"  [keys] now using {self.key_pool.label(self.api_key)} for role '{self.role}'.")
        return True

    @staticmethod
    def _extract_error_message(resp: requests.Response | None) -> str:
        if resp is None:
            return "no HTTP response"
        try:
            body = resp.json()
        except ValueError:
            return redact_secrets(resp.text)[:350]
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            return redact_secrets(err.get("message") or json.dumps(err))[:350]
        return redact_secrets(json.dumps(body))[:350]

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        payload: dict[str, Any] | None = None,
        label: str,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        eff_timeout = self.request_timeout if timeout is None else min(timeout, self.request_timeout)

        def _call() -> dict[str, Any]:
            resp = self.session.request(method, url, json=payload, timeout=eff_timeout)
            if resp.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {resp.status_code}: {self._extract_error_message(resp)}",
                    response=resp,
                )
            return resp.json()

        try:
            return retry_with_backoff(
                _call, label=label, max_attempts=self.max_retries, base_delay=2.0
            )
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else 0
            msg = self._extract_error_message(exc.response)
            if status == 429 or "quota" in msg.lower() or "RESOURCE_EXHAUSTED" in msg:
                raise QuotaExhaustedError(f"Gemini quota exhausted ({status}): {msg}") from None
            raise GeminiAPIError(f"Gemini API error ({status}): {msg}") from None
        except requests.RequestException as exc:
            # Wrap network timeouts/connection resets as GeminiAPIError so generate_text()
            # can cleanly fall back to the next healthy Gemini model.
            raise GeminiAPIError(f"Gemini network error: {describe_error(exc)}") from None

    def list_models(self) -> list[str]:
        url = f"{self.api_base}/{self.api_version}/models"
        data = self._request_json("GET", url, label="gemini list models", timeout=45)
        names: list[str] = []
        for item in data.get("models") or []:
            name = str(item.get("name", "")).removeprefix("models/")
            methods = item.get("supportedGenerationMethods") or []
            if name and (not methods or "generateContent" in methods):
                names.append(name)
        return names

    def resolve_model(self) -> str:
        if self.model:
            return self.model
        available: list[str] = []
        try:
            available = self.list_models()
        except Exception as exc:  # noqa: BLE001
            print(f"  [gemini] Could not list models ({describe_error(exc)}); using fallback list.")
        for preferred in DEFAULT_GEMINI_MODELS:
            if not available or preferred in available:
                self.model = preferred
                return self.model
        flash = [m for m in available if "flash" in m and "image" not in m]
        self.model = (flash or available or list(DEFAULT_GEMINI_MODELS))[0]
        return self.model

    def _candidate_models(self) -> list[str]:
        primary = self.resolve_model()
        if primary in DEFAULT_GEMINI_MODELS:
            idx = DEFAULT_GEMINI_MODELS.index(primary)
            # Fall back downward to lighter/older models first (never escalate on quota hit)
            ordered = list(DEFAULT_GEMINI_MODELS[idx:]) + list(DEFAULT_GEMINI_MODELS[:idx])
        else:
            ordered = [primary] + list(DEFAULT_GEMINI_MODELS)
        return ordered[: self.max_model_attempts]

    def generate_text(
        self,
        parts: list[dict[str, Any]],
        *,
        json_mode: bool = True,
        temperature: float = 0.35,
        max_output_tokens: int = 2048,
    ) -> str:
        errors: list[str] = []
        quota_fallbacks = 0

        for model in self._candidate_models():
            use_json = json_mode
            while True:
                self.quota_tracker.consume_gemini_call()
                gen_cfg: dict[str, Any] = {
                    "temperature": temperature,
                    "maxOutputTokens": max_output_tokens,
                }
                if use_json:
                    gen_cfg["responseMimeType"] = "application/json"

                url = f"{self.api_base}/{self.api_version}/models/{model}:generateContent"
                payload = {
                    "contents": [{"role": "user", "parts": parts}],
                    "generationConfig": gen_cfg,
                }
                try:
                    data = self._request_json(
                        "POST", url, payload=payload, label=f"gemini generate ({model})"
                    )
                except QuotaExhaustedError as exc:
                    errors.append(f"{model}: {exc}")
                    # Preferred recovery: burn this key and retry the SAME model
                    # on a fresh quota bucket. Only if no key is left do we fall
                    # back to a lighter model, and only then give up.
                    if self._rotate_key(f"{model} quota"):
                        continue
                    if quota_fallbacks < 1:
                        quota_fallbacks += 1
                        print(f"  [gemini] {model} quota hit; trying one lighter model.")
                        break
                    raise
                except GeminiAPIError as exc:
                    msg = str(exc)
                    if use_json and ("responseMimeType" in msg or "response_mime_type" in msg):
                        use_json = False
                        continue
                    errors.append(f"{model}: {msg[:180]}")
                    break

                self.model = model
                return self._parse_response_text(data)

        raise GeminiAPIError("All attempted Gemini models failed: " + " | ".join(errors))

    @staticmethod
    def _parse_response_text(data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            fb = data.get("promptFeedback") or {}
            raise GeminiAPIError(
                f"Gemini returned no candidates (blockReason={fb.get('blockReason', 'none')})."
            )
        cand = candidates[0]
        parts = cand.get("content", {}).get("parts") or []
        text = "\n".join(str(p.get("text", "")) for p in parts if p.get("text")).strip()
        if not text:
            raise GeminiAPIError(
                f"Gemini returned empty text (finishReason={cand.get('finishReason', 'unknown')})."
            )
        return text

    def embed_text(self, text: str, *, model: str = "text-embedding-004") -> list[float] | None:
        """Optional remote semantic embedding; returns None on error so local fallback applies."""
        if not self.quota_tracker.can_call_gemini():
            return None
        try:
            self.quota_tracker.consume_gemini_call()
            url = f"{self.api_base}/{self.api_version}/models/{model}:embedContent"
            payload = {
                "model": f"models/{model}",
                "content": {"parts": [{"text": text[:3000]}]},
            }
            data = self._request_json("POST", url, payload=payload, label="gemini embed", timeout=45)
            values = (data.get("embedding") or {}).get("values") or []
            if values:
                return [round(float(v), 5) for v in values]
        except Exception as exc:  # noqa: BLE001
            print(f"  [gemini] Remote embedding skipped ({describe_error(exc)}); using local semantic vector.")
        return None

    # -- Optional Gemini Files API (full-video multimodal with guaranteed remote cleanup) ---
    def upload_file_for_inspection(self, video_path: Path, mime_type: str = "video/mp4") -> dict[str, Any]:
        """Upload video to Gemini Files API and poll until ACTIVE."""
        upload_url = f"{self.api_base}/upload/{self.api_version}/files"
        raw_bytes = video_path.read_bytes()
        headers = {
            "x-goog-api-key": self.api_key,
            "X-Goog-Upload-Protocol": "raw",
            "X-Goog-Upload-Header-Content-Length": str(len(raw_bytes)),
            "X-Goog-Upload-Header-Content-Type": mime_type,
            "Content-Type": mime_type,
        }
        resp = requests.post(upload_url, headers=headers, data=raw_bytes, timeout=300)
        if resp.status_code >= 400:
            raise GeminiAPIError(
                f"Gemini Files upload failed ({resp.status_code}): {self._extract_error_message(resp)}"
            )
        file_obj = (resp.json() or {}).get("file") or {}
        name = str(file_obj.get("name") or "")
        if not name:
            raise GeminiAPIError("Gemini Files upload response missing file.name")

        # Poll until state == ACTIVE
        deadline = time.monotonic() + 180.0
        while str(file_obj.get("state") or "").upper() == "PROCESSING":
            if time.monotonic() > deadline:
                self.delete_uploaded_file(name)
                raise GeminiAPIError("Timed out waiting for Gemini Files API video processing.")
            time.sleep(3.0)
            status_url = f"{self.api_base}/{self.api_version}/{name}"
            file_obj = self._request_json("GET", status_url, label="gemini file status", timeout=30)

        if str(file_obj.get("state") or "").upper() == "FAILED":
            self.delete_uploaded_file(name)
            raise GeminiAPIError("Gemini Files API failed to process uploaded video.")
        return file_obj

    def delete_uploaded_file(self, file_name: str) -> None:
        if not file_name:
            return
        try:
            url = f"{self.api_base}/{self.api_version}/{file_name}"
            self.session.delete(url, timeout=30)
        except Exception:  # noqa: BLE001
            pass


class GeminiVideoAnalyzer:
    """Multimodal video quality reviewer, topic intelligence extractor, and deep SEO generator."""

    def __init__(self, config: PipelineConfig, client: GeminiRestClient) -> None:
        self.config = config
        self.client = client

    def _build_analysis_prompt(
        self,
        *,
        filename: str,
        tech_report: TechnicalQualityReport,
        recent_topics: list[str],
        repair_defects: list[str] | None = None,
    ) -> str:
        chapters_note = (
            f"Because the video is {int(tech_report.duration_sec)}s long, generate 3 to 6 accurate "
            f"chapter markers starting at 00:00 and strictly below {int(tech_report.duration_sec)}s, "
            "grounded in the timestamp banners visible on the storyboard and the spoken audio."
            if tech_report.duration_sec >= 45.0
            else "Short clip (<45s): leave chapters as an empty list []."
        )
        recent_block = (
            ", ".join(recent_topics[-12:]) if recent_topics else "(channel starting fresh — no prior topics)"
        )
        repair_section = ""
        if repair_defects:
            bullet_list = "\n".join(f"- {d}" for d in repair_defects)
            repair_section = (
                "\nCRITICAL REPAIR REQUIRED — your previous SEO output failed specificity validation:\n"
                f"{bullet_list}\nFix EVERY defect above while staying 100% faithful to the actual video.\n"
            )

        return f"""You are an elite YouTube Content Quality Auditor, Channel Strategist, and Multimodal SEO Specialist.
Channel Niche: {self.config.channel_niche}
Channel Language: {self.config.channel_language}
Video Technical Metadata: duration={tech_report.duration_sec:.1f}s, resolution={tech_report.width}x{tech_report.height}, audio_mean_db={tech_report.audio_mean_db}
Filename (weak hint only — NEVER copy into title): {filename}
Recent channel topics (for narrative awareness): {recent_block}
{repair_section}
INSTRUCTIONS:
1. INSPECT the actual attached visuals (timestamped storyboard + keyframes) and spoken audio carefully.
2. QUALITY GATE (score 0-100; minimum publish bar is {self.config.min_quality_score}):
   - Set is_usable=false if the video is blurry/unreadable, off-niche, incomplete/abruptly cut off, incoherent, unintelligible audio, or low-value filler.
   - Give a specific, factual rejection_reason if is_usable=false or score < {self.config.min_quality_score}.
3. DEEP VIDEO-SPECIFIC SEO (NO GENERIC FILLER):
   - NEVER use generic clichés like "Welcome to my channel", "In this video we talk about everything", "Must watch video", or raw filenames.
   - Title (35-70 chars preferred, hard max 100): crisp, specific promise grounded directly in what is shown/spoken.
   - Description (>=180 chars): concrete hook referencing actual facts/steps in THIS video, structured takeaways, and 3-5 topic hashtags.
   - {chapters_note}
   - Tags: 6 to 15 specific YouTube search phrases grounded in the video (no filler tags like 'video' or 'viral').
   - Category: pick the best matching YouTube category_name and numeric category_id (e.g. Education=27, Howto & Style=26, Science & Technology=28, People & Blogs=22, Entertainment=24).
4. TOPIC INTELLIGENCE & NARRATIVE SEQUENCING:
   - canonical_topic: precise 3-8 word topic describing the core subject.
   - theme_cluster: broader channel pillar slug (e.g. "emergency-savings", "index-investing", "tax-strategy").
   - angle: unique angle of this exact video.
   - difficulty_level: strictly one of "foundational", "intermediate", or "advanced".
   - prerequisite_topics: 0-3 foundational topics a viewer ideally watches BEFORE this video.
   - next_logical_topics: 1-3 logical follow-up topics that naturally come AFTER this video.
   - observed_moments: 2-5 concrete facts, visuals, or spoken points actually observed in the media.

Return STRICT JSON matching this exact schema:
{{
  "is_usable": true,
  "quality_score": 88,
  "quality_breakdown": {{
    "visual_clarity": 90,
    "audio_intelligibility": 88,
    "content_depth": 86,
    "completeness": 88,
    "pacing_and_hook": 88
  }},
  "rejection_reason": "",
  "canonical_topic": "3-8 word canonical topic",
  "theme_cluster": "kebab-case-pillar",
  "angle": "specific framing of this video",
  "subtopics": ["concrete subtopic 1", "concrete subtopic 2"],
  "keywords": ["8 to 15 specific search keywords grounded in video"],
  "difficulty_level": "foundational",
  "prerequisite_topics": [],
  "next_logical_topics": ["natural next topic 1"],
  "observed_moments": ["00:05 concrete visual or spoken moment"],
  "summary": "2-sentence factual summary of what happens in this video.",
  "seo": {{
    "title": "Specific video-grounded title",
    "description": "Deep video-specific description with concrete takeaways and hashtags",
    "chapters": [{{"timestamp": "00:00", "title": "Opening section"}}],
    "tags": ["specific tag 1", "specific tag 2", "specific tag 3"],
    "category_name": "Education",
    "category_id": "27"
  }}
}}"""

    def _build_media_parts(
        self,
        *,
        video_path: Path,
        tech_report: TechnicalQualityReport,
        uploaded_file_uri: str | None = None,
    ) -> list[dict[str, Any]]:
        parts: list[dict[str, Any]] = []
        if uploaded_file_uri:
            parts.append({"fileData": {"mimeType": "video/mp4", "fileUri": uploaded_file_uri}})
            return parts

        if tech_report.storyboard_path and tech_report.storyboard_path.exists():
            parts.append(_inline_media_part(tech_report.storyboard_path, "image/jpeg"))
        for kf in tech_report.keyframe_paths[:2]:
            if kf.exists():
                parts.append(_inline_media_part(kf, "image/jpeg"))
        if tech_report.audio_sample_path and tech_report.audio_sample_path.exists():
            mime = (
                "audio/mpeg"
                if tech_report.audio_sample_path.suffix.lower() == ".mp3"
                else "audio/wav"
            )
            parts.append(_inline_media_part(tech_report.audio_sample_path, mime))
        return parts

    def _parse_analysis_payload(
        self,
        data: dict[str, Any],
        *,
        filename: str,
        tech_report: TechnicalQualityReport,
    ) -> MultimodalAnalysis:
        try:
            score = int(round(float(data.get("quality_score", 0))))
        except (TypeError, ValueError):
            score = 0
        score = max(0, min(100, score))

        raw_diff = str(data.get("difficulty_level") or "foundational").strip().lower()
        difficulty = raw_diff if raw_diff in {"foundational", "intermediate", "advanced"} else "foundational"

        canonical_topic = str(data.get("canonical_topic") or "").strip()
        theme_cluster = re.sub(
            r"[^a-z0-9-]+", "-", str(data.get("theme_cluster") or "general").strip().lower()
        ).strip("-") or "general"
        angle = str(data.get("angle") or "").strip()
        subtopics = [str(s).strip() for s in (data.get("subtopics") or []) if str(s).strip()][:8]
        keywords = [str(k).strip() for k in (data.get("keywords") or []) if str(k).strip()][:15]
        prereqs = [
            str(p).strip() for p in (data.get("prerequisite_topics") or []) if str(p).strip()
        ][:4]
        next_topics = [
            str(n).strip() for n in (data.get("next_logical_topics") or []) if str(n).strip()
        ][:4]
        observed = [
            str(m).strip() for m in (data.get("observed_moments") or []) if str(m).strip()
        ][:8]
        summary = str(data.get("summary") or "").strip()

        seo_raw = data.get("seo") if isinstance(data.get("seo"), dict) else {}
        chapters: list[ChapterMarker] = []
        for ch in seo_raw.get("chapters") or []:
            if isinstance(ch, dict) and ch.get("timestamp") and ch.get("title"):
                chapters.append(
                    ChapterMarker(
                        timestamp=str(ch["timestamp"]).strip(),
                        title=str(ch["title"]).strip()[:80],
                    )
                )

        cat_name = str(seo_raw.get("category_name") or "Education").strip()
        cat_id = resolve_youtube_category_id(
            str(seo_raw.get("category_id") or ""),
            cat_name,
            fallback=self.config.default_youtube_category_id,
        )
        raw_tags = seo_raw.get("tags") or []
        if isinstance(raw_tags, str):
            raw_tags = [t.strip() for t in raw_tags.split(",") if t.strip()]

        seo = SEOMetadata(
            title=str(seo_raw.get("title") or "").strip()[:100],
            description=str(seo_raw.get("description") or "").strip()[:5000],
            tags=clean_youtube_tags([str(t) for t in raw_tags]),
            category_id=cat_id,
            category_name=cat_name,
            chapters=chapters,
            language=self.config.channel_language,
        )
        ensure_chapters_in_description(seo)

        is_usable = bool(data.get("is_usable", False)) and score >= self.config.min_quality_score
        rejection_reason = str(data.get("rejection_reason") or "").strip()
        if not is_usable and not rejection_reason:
            rejection_reason = (
                f"AI quality score {score}/100 is below threshold {self.config.min_quality_score}."
            )

        # Build semantic embedding (optional remote Gemini embedding, deterministic local fallback)
        embedding: list[float] = []
        if self.config.enable_remote_embeddings and is_usable:
            embed_input = " | ".join(
                filter(None, [canonical_topic, theme_cluster, angle, ", ".join(keywords), summary])
            )
            remote = self.client.embed_text(embed_input)
            if remote:
                embedding = remote
        if not embedding:
            embedding = build_local_semantic_embedding(
                canonical_topic=canonical_topic,
                theme_cluster=theme_cluster,
                angle=angle,
                subtopics=subtopics,
                keywords=keywords,
                summary=summary,
            )

        breakdown = {
            str(k): int(v)
            for k, v in (data.get("quality_breakdown") or {}).items()
            if isinstance(v, (int, float))
        }

        return MultimodalAnalysis(
            is_usable=is_usable,
            quality_score=score,
            quality_breakdown=breakdown,
            rejection_reason=rejection_reason,
            canonical_topic=canonical_topic,
            theme_cluster=theme_cluster,
            angle=angle,
            subtopics=subtopics,
            keywords=keywords,
            difficulty_level=difficulty,
            prerequisite_topics=prereqs,
            next_logical_topics=next_topics,
            observed_moments=observed,
            summary=summary,
            seo=seo,
            embedding=embedding,
            model_used=self.client.model or self.config.gemini_model,
        )

    def analyze(
        self,
        *,
        video_path: Path,
        filename: str,
        tech_report: TechnicalQualityReport,
        recent_topics: list[str],
    ) -> MultimodalAnalysis:
        uploaded_file_name = ""
        uploaded_file_uri: str | None = None
        use_files = (
            self.config.gemini_use_files_api
            and video_path.exists()
            and tech_report.file_size_bytes <= self.config.gemini_max_files_api_mb * 1024 * 1024
        )
        try:
            if use_files:
                file_obj = self.client.upload_file_for_inspection(video_path)
                uploaded_file_name = str(file_obj.get("name") or "")
                uploaded_file_uri = str(file_obj.get("uri") or "")

            media_parts = self._build_media_parts(
                video_path=video_path,
                tech_report=tech_report,
                uploaded_file_uri=uploaded_file_uri,
            )

            # Attempt 1 (+ automatic 1-shot SEO specificity repair if usable but SEO was generic)
            defects: list[str] | None = None
            analysis: MultimodalAnalysis | None = None
            for attempt in range(2):
                prompt = self._build_analysis_prompt(
                    filename=filename,
                    tech_report=tech_report,
                    recent_topics=recent_topics,
                    repair_defects=defects,
                )
                raw = self.client.generate_text([{"text": prompt}] + media_parts, json_mode=True)
                try:
                    parsed = _extract_json_object(raw)
                except (json.JSONDecodeError, ValueError) as exc:
                    raise GeminiAPIError(
                        f"Gemini returned invalid JSON ({exc}): {redact_secrets(raw)[:200]}"
                    ) from None

                analysis = self._parse_analysis_payload(
                    parsed, filename=filename, tech_report=tech_report
                )
                if not analysis.is_usable or analysis.seo is None:
                    return analysis

                defects = validate_seo_specificity(
                    analysis.seo,
                    filename=filename,
                    duration_sec=tech_report.duration_sec,
                    canonical_topic=analysis.canonical_topic,
                    keywords=analysis.keywords,
                    observed_moments=analysis.observed_moments,
                )
                if not defects:
                    return analysis
                if attempt == 0:
                    print(
                        f"  [seo-guard] Attempt 1 had {len(defects)} SEO specificity issue(s); "
                        "requesting grounded repair..."
                    )

            assert analysis is not None
            analysis.is_usable = False
            analysis.rejection_reason = (
                "Generated SEO failed specificity guard after repair: " + "; ".join(defects or [])
            )
            return analysis
        finally:
            if uploaded_file_name:
                self.client.delete_uploaded_file(uploaded_file_name)
