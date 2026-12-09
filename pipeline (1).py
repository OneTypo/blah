#!/usr/bin/env python3
"""One Typo Away - autonomous "Million-Dollar Mistakes & Loopholes" 3D Shorts factory.

Architecture: Groq LPU API (story/script/direction/SEO) + Cloudflare Workers AI
(Deepgram Aura-2 TTS, Nova-3 alignment, FLUX plates) + Three.js r186 rendered in
headless Playwright Chromium + FFmpeg mastering + frame-by-frame QA.
Embedded skills: threejs-animation, shot-director, webapp-testing, watch, rea-video.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import dataclasses
import datetime
import difflib
import functools
import http.server
import io
import json
import logging
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type

import numpy as np
import requests
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

try:
    from scipy import signal as sp_signal
except ImportError:  # optional
    sp_signal = None
try:
    from playwright.sync_api import sync_playwright
except ImportError:  # optional until render
    sync_playwright = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
log = logging.getLogger("factory")
logging.getLogger("urllib3").setLevel(logging.WARNING)

W, H, FPS = 1920, 1080, 30

# ----------------------------------------------------------------------------
# Pydantic v1/v2 compatibility
# ----------------------------------------------------------------------------
def model_to_dict(m: BaseModel) -> Dict[str, Any]:
    return m.model_dump() if hasattr(m, "model_dump") else m.dict()


def model_from_dict(cls: Type[BaseModel], d: Dict[str, Any]) -> BaseModel:
    return cls.model_validate(d) if hasattr(cls, "model_validate") else cls.parse_obj(d)


def model_json_schema(cls: Type[BaseModel]) -> Dict[str, Any]:
    return cls.model_json_schema() if hasattr(cls, "model_json_schema") else cls.schema()


# ----------------------------------------------------------------------------
# Global constants
# ----------------------------------------------------------------------------
NICHE_DNA_PROMPT = (
    "You write for the YouTube Shorts channel 'One Typo Away', niche 'Million-Dollar Mistakes & Loopholes': "
    "true, verifiable stories where a tiny oversight, fine-print loophole or system glitch created or destroyed "
    "$100K to $10B+. Audience: US/UK/CA/AU. Every fact must be real and checkable; if unsure, choose a different case."
)

COMPETITOR_AND_CLICHE_BLOCKLIST = [
    "sultan hunting dogs", "michael iii", "basil macedonian", "isaac newton", "south sea bubble", "balmis",
    "smallpox orphans", "pistol pete eaton", "bonnie vale", "sam brannan", "tulip mania", "enron", "madoff",
    "blockbuster", "titanic", "chernobyl", "cleopatra", "julius caesar", "emu war", "trojan horse", "pompeii",
    "salem witch", "gamestop", "ftx", "bankman", "theranos", "elizabeth holmes",
]

NICHE_SUB_PILLARS = {
    "A": "Typo, Unit & Math Blunders (missing punctuation, decimal, unit mismatch, spreadsheet/integer errors)",
    "B": "Everyday Corporate & Promo Loopholes (airline miles, rewards, coupons, contests, lottery rules)",
    "C": "Fine-Print Contract & Legal Traps (single clause, comma, trademark, literal-contract lawsuits)",
    "D": "Wall Street, Banking & Market Glitches (fat-finger trades, rogue algos, arbitrage, wire glitches)",
    "E": "Engineering & Industrial Near-Misses (fasteners, tolerances, ignored junior engineer memos, recalls)",
    "F": "Pricing, Mint & Monopoly Gambles (price glitches, minting errors, contrarian business bets)",
}
HISTORICAL_ERAS = [
    "Gilded Age & Early Corporate Finance (1870-1914)", "Interwar & Roaring Twenties Markets (1918-1939)",
    "Post-War Industrial & Aviation Boom (1945-1969)", "Space Age & Early Mainframe Computing (1960-1979)",
    "1980s Wall Street, M&A & Consumer Tech (1980-1989)", "Dot-Com Boom & Globalized Commerce (1990-1999)",
    "Early 2000s Digital & Retail Era (2000-2009)", "Modern Fintech, Cloud & Algorithmic Era (2010-2025)",
]
TIER1_REGIONS = [
    "United States (Wall Street, Banking & New York Courts)",
    "United States (Silicon Valley, Aerospace & Retail Giants)",
    "United Kingdom & City of London Financial District",
    "Canada & North American Industrial Corridors",
    "Western Europe, Switzerland & European Aviation/Manufacturing",
    "Japan & East Asian Electronics/Stock Exchanges",
    "Australia, New Zealand & Pacific Trade Hubs",
]
TWIST_ARCHETYPES = [
    "Microscopic Typo Destroys Massive Capital Asset", "Everyday Customer Legally Beats Rigged Corporate Promo",
    "Single Contract Clause Reverses Fortune Ownership", "Fat-Finger Order or Software Bug Triggers Market Chaos",
    "Arrogant Executive Silences Junior Engineer Before Disaster", "Bizarre Legal Technicality Wins Seemingly Impossible Lawsuit",
    "Quiet Arbitrageur Exploits Pricing Discrepancy", "Overlooked Physical Tolerance Causes Historic Recall",
]
PROTAGONIST_ROLES = [
    "junior software programmer", "detail-obsessed mechanical engineer", "sharp everyday bargain hunter",
    "rookie trading-floor clerk", "small-town contract attorney", "independent garage inventor",
    "factory quality-assurance inspector", "forensic corporate auditor", "frequent-flyer math enthusiast",
    "stubborn startup co-founder",
]

CURATED_COLOR_PALETTES = {
    "wall_street_midnight_gold": {"sky": "#0E1B3D", "shadow": "#090F24", "rim": "#F59E0B", "accent": "#EF4444", "mid": "#1E4E68", "skin": "#E89A8C"},
    "aerospace_cobalt_amber": {"sky": "#1A4DB3", "shadow": "#122142", "rim": "#F97316", "accent": "#FACC15", "mid": "#334155", "skin": "#E69588"},
    "courtroom_mahogany_ivory": {"sky": "#1F2937", "shadow": "#261612", "rim": "#E07A5F", "accent": "#F2B830", "mid": "#F5E6C8", "skin": "#E5988B"},
    "casino_emerald_crimson": {"sky": "#0F3D3E", "shadow": "#0B1F22", "rim": "#F4A261", "accent": "#E63946", "mid": "#2A9D8F", "skin": "#EAA094"},
    "industrial_ochre_abyss": {"sky": "#C8553D", "shadow": "#133C4A", "rim": "#F79D65", "accent": "#F4C06F", "mid": "#2D4059", "skin": "#E49486"},
}

FULL_BLEED_STYLE_SUFFIX = (
    "Full-bleed edge-to-edge stylized 2.5D/3D cinematic comic illustration, crisp hand-inked outlines, dramatic "
    "volumetric rim lighting, deep chiaroscuro shadows, expressive caricatured characters and detailed mechanical "
    "or financial props, rich saturated complementary colors, strong foreground-to-background 3D depth separation, "
    "full-frame 16:9 widescreen composition filling the entire canvas with zero borders, zero black bars, zero "
    "frames, zero text, zero watermarks, zero speech bubbles"
)

# move -> dict(p0,p1,e0,e1,fov0,fov1)  (positions in world units, euler in radians)
SEALED_CAMERA_MOVES: Dict[str, Dict[str, Any]] = {
    "static_hold": dict(p0=[0, 0, 9.35], p1=[0, 0, 9.35], fov0=42, fov1=42),
    "dolly_push_in": dict(p0=[0, 0, 10.1], p1=[0, 0.12, 8.15], fov0=42, fov1=42),
    "dolly_pull_out": dict(p0=[0, 0.12, 8.15], p1=[0, 0, 10.25], fov0=42, fov1=42),
    "truck_left": dict(p0=[0.62, 0, 9.25], p1=[-0.62, 0, 9.25], fov0=42, fov1=42),
    "truck_right": dict(p0=[-0.62, 0, 9.25], p1=[0.62, 0, 9.25], fov0=42, fov1=42),
    "pedestal_up": dict(p0=[0, -0.82, 9.25], p1=[0, 0.82, 9.25], fov0=42, fov1=42),
    "pedestal_down": dict(p0=[0, 0.82, 9.25], p1=[0, -0.82, 9.25], fov0=42, fov1=42),
    "pan_left": dict(p0=[0, 0, 9.35], p1=[0, 0, 9.35], e0=[0, 0.055, 0], e1=[0, -0.055, 0], fov0=42, fov1=42),
    "pan_right": dict(p0=[0, 0, 9.35], p1=[0, 0, 9.35], e0=[0, -0.055, 0], e1=[0, 0.055, 0], fov0=42, fov1=42),
    "tilt_up": dict(p0=[0, 0, 9.35], p1=[0, 0, 9.35], e0=[-0.068, 0, 0], e1=[0.068, 0, 0], fov0=42, fov1=42),
    "tilt_down": dict(p0=[0, 0, 9.35], p1=[0, 0, 9.35], e0=[0.068, 0, 0], e1=[-0.068, 0, 0], fov0=42, fov1=42),
    "zoom_in_optical": dict(p0=[0, 0, 9.45], p1=[0, 0, 9.45], fov0=44, fov1=33),
    "crane_rise_reveal": dict(p0=[0, -0.92, 8.75], p1=[0, 1.02, 10.15], e0=[0.05, 0, 0], e1=[-0.05, 0, 0], fov0=42, fov1=42),
    "crane_drop_descent": dict(p0=[0, 1.02, 10.15], p1=[0, -0.82, 8.65], e0=[-0.05, 0, 0], e1=[0.04, 0, 0], fov0=42, fov1=42),
    "orbit_arc_left": dict(p0=[0.85, 0.1, 9.35], p1=[-0.85, 0.1, 9.35], e0=[0, 0.075, 0], e1=[0, -0.075, 0], fov0=42, fov1=42),
    "orbit_arc_right": dict(p0=[-0.85, 0.1, 9.35], p1=[0.85, 0.1, 9.35], e0=[0, -0.075, 0], e1=[0, 0.075, 0], fov0=42, fov1=42),
    "whip_pan_transition": dict(p0=[-0.92, 0, 8.95], p1=[0.92, 0, 8.95], e0=[0, -0.105, 0], e1=[0, 0.105, 0], fov0=42, fov1=42),
    "dolly_zoom_vertigo": dict(p0=[0, 0, 10.35], p1=[0, 0, 7.95], fov0=36, fov1=48),
    "handheld_tension": dict(p0=[0, 0, 9.05], p1=[0.14, 0.17, 8.70], e0=[0, 0, -0.015], e1=[0, 0, 0.018], fov0=42, fov1=42),
    "low_track_chase": dict(p0=[-0.68, -0.62, 8.85], p1=[0.68, -0.42, 8.35], e0=[0.06, -0.04, 0], e1=[0.05, 0.04, 0], fov0=42, fov1=42),
    "overhead_pullback": dict(p0=[0, 0.78, 8.25], p1=[0, 1.32, 10.35], e0=[-0.075, 0, 0], e1=[-0.105, 0, 0], fov0=42, fov1=42),
    "parallax_depth_drift": dict(p0=[-0.42, -0.22, 9.55], p1=[0.42, 0.28, 8.85], fov0=42, fov1=42),
}

VOICE_CASTING_MAP = {
    "NARRATOR": dict(speaker="orion", semitones=0.0, edge="en-US-AndrewMultilingualNeural"),
    "EXEC_VILLAIN": dict(speaker="draco", semitones=-1.4, edge="en-US-BrianNeural"),
    "WISE_EXPERT": dict(speaker="odysseus", semitones=-0.6, edge="en-GB-RyanNeural"),
    "HERO_UNDERDOG": dict(speaker="apollo", semitones=0.0, edge="en-US-ChristopherNeural"),
    "WOMAN_SHARP": dict(speaker="athena", semitones=0.0, edge="en-US-AvaMultilingualNeural"),
    "ROOKIE_YOUTH": dict(speaker="aurora", semitones=1.2, edge="en-US-AnaNeural"),
}
DEFAULT_GROQ_MODEL_CHAIN = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "qwen/qwen3-32b", "llama-3.1-8b-instant"]
DEFAULT_OPENROUTER_FREE_CHAIN = ["meta-llama/llama-3.3-70b-instruct:free", "qwen/qwen3-32b:free", "google/gemma-3-27b-it:free"]
SFX_KEYS = ["whoosh_transition", "bass_impact_twist", "coin_clink", "cash_register", "gavel_slam", "alarm_ping",
            "knock_or_tap", "tension_riser", "thunder_or_storm", "triumph_chime"]
BEATS = ["hook", "context", "twist_setup", "escalation", "climax_reversal", "payoff", "resolution"]
PROP_TYPES = ["gold_coins", "stock_bars", "pillars", "sparks_embers", "floating_docs", "warning_beacons", "dust_motes"]


# ----------------------------------------------------------------------------
# Pydantic schemas
# ----------------------------------------------------------------------------
class StoryCandidate(BaseModel):
    title_concept: str
    company_or_subject: str
    dollar_impact_label: str
    era: str = ""
    region: str = ""
    pillar: str = "A"
    hook_opening: str
    doubter_quote: str
    loophole_or_mistake_mechanism: str
    everyday_analogy: str
    viewer_takeaway: str
    hook_score: int = 0
    escalation_score: int = 0
    payoff_score: int = 0
    visual_staging_score: int = 0
    overall_score: int = 0


class TopicProposalBatch(BaseModel):
    candidates: List[StoryCandidate]


class CharacterAnchor(BaseModel):
    name: str
    persona: str = "NARRATOR"
    visual_anchor: str


class DialogueSegment(BaseModel):
    index: int = 0
    beat_role: str = "context"
    speaker: str = "NARRATOR"
    text: str
    emotion: str = "calm"
    pause_after_sec: float = 0.14


class EpisodeScriptPackage(BaseModel):
    title: str
    slug: str
    pillar: str = "A"
    historical_context: str = ""
    color_palette_id: str = "wall_street_midnight_gold"
    bpm: int = 104
    characters: List[CharacterAnchor]
    segments: List[DialogueSegment]


class PlateSpec(BaseModel):
    plate_id: str
    prompt: str
    mood_lighting: str = ""
    seed_offset: int = 0


class ShotSpec(BaseModel):
    shot_index: int = 0
    beat_role: str = "context"
    plate_id: str = "plate_01"
    subject_and_action: str = ""
    shot_size: str = "MS"
    scale_reference: str = ""
    angle_and_height: str = "eye_level"
    lens_mm: int = 35
    camera_move: str = "dolly_push_in"
    start_frame_pose: str = ""
    end_frame_pose: str = ""
    speed_curve: str = "smooth"
    holds: str = ""
    screen_direction: str = "L_TO_R"
    start_sec: float = 0.0
    end_sec: float = 2.0
    sound_cut_cue: str = "none"
    editorial_callout: str = ""
    has_character_rig: bool = True
    character_morph_state: str = "neutral"
    prop_type: str = "dust_motes"
    light_color_hex: str = "#F59E0B"
    crowd_count: int = 0


class ShotDirectorPlan(BaseModel):
    story_time_span: str = ""
    screen_time_sec: float = 0.0
    bpm: int = 104
    plates: List[PlateSpec]
    shots: List[ShotSpec]


class WatchFinding(BaseModel):
    timestamp: str = "00:00"
    category: str = "general"
    observation: str = ""
    severity: str = "info"


class WatchAndReaAuditResult(BaseModel):
    frame_0_poster_ok: bool = True
    hook_aligned: bool = True
    captions_ok: bool = True
    audio_mix_ok: bool = True
    full_bleed_3d_ok: bool = True
    composite_score: int = 80
    findings: List[WatchFinding] = Field(default_factory=list)
    repair_directives: List[str] = Field(default_factory=list)


class SeoVideoBlock(BaseModel):
    primary_title: str
    ab_titles: List[str]
    description_hook: str
    historical_context_note: str
    engagement_cta: str
    hashtags: List[str]
    tags_csv: str
    pinned_comment: str


# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
@dataclasses.dataclass
class Config:
    groq_key: str
    cf_account: str
    cf_token: str
    openrouter_key: str
    github_token: str
    github_repo: str
    groq_chain: List[str]
    cf_image_model: str
    cf_image_steps: int
    custom_topics: List[str]
    count: int
    output_dir: Path
    skip_qa: bool

    @classmethod
    def from_env(cls, args: argparse.Namespace) -> "Config":
        e = os.environ.get
        chain = [m.strip() for m in (e("GROQ_MODEL_CHAIN") or "").split(",") if m.strip()] or list(DEFAULT_GROQ_MODEL_CHAIN)
        return cls(
            groq_key=e("GROQ_API_KEY", ""), cf_account=e("CLOUDFLARE_ACCOUNT_ID", ""), cf_token=e("CLOUDFLARE_API_TOKEN", ""),
            openrouter_key=e("OPENROUTER_API_KEY", ""), github_token=e("GITHUB_TOKEN", ""), github_repo=e("GITHUB_REPOSITORY", ""),
            groq_chain=chain, cf_image_model=e("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-2-klein-4b"),
            cf_image_steps=int(e("CF_IMAGE_STEPS", "6") or 6),
            custom_topics=[e("CUSTOM_TOPIC_1", ""), e("CUSTOM_TOPIC_2", "")],
            count=args.count, output_dir=Path(args.output_dir), skip_qa=args.skip_qa,
        )

    def validate(self) -> None:
        missing = [n for n, v in (("GROQ_API_KEY", self.groq_key), ("CLOUDFLARE_ACCOUNT_ID", self.cf_account),
                                  ("CLOUDFLARE_API_TOKEN", self.cf_token)) if not v]
        if missing:
            raise EnvironmentError("Missing secrets: %s. Add them under GitHub Repository Settings -> Secrets and variables -> Actions." % ", ".join(missing))
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise EnvironmentError("%s is not installed" % tool)


def run(cmd: List[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def ffprobe_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)]).stdout
    return float(out.decode().strip() or 0)


# ----------------------------------------------------------------------------
# GitHub history (remote dedup)
# ----------------------------------------------------------------------------
def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower()).strip()


class GitHubHistoryClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg

    def fetch_previous_release_topics(self) -> List[str]:
        if not (self.cfg.github_repo and self.cfg.github_token):
            return []
        try:
            r = requests.get("https://api.github.com/repos/%s/releases?per_page=100" % self.cfg.github_repo,
                             headers={"Authorization": "Bearer " + self.cfg.github_token, "Accept": "application/vnd.github+json"}, timeout=30)
            r.raise_for_status()
        except Exception as ex:
            log.warning("GitHub history unavailable: %s", type(ex).__name__)
            return []
        out: List[str] = []
        for rel in r.json():
            out.append(rel.get("name") or "")
            for line in (rel.get("body") or "").splitlines():
                m = re.match(r"\s*[-*]?\s*(Title|Subject|Company|Slug)\s*:\s*(.+)", line, re.I)
                if m:
                    out.append(m.group(2).strip())
        return [o for o in out if o]

    @staticmethod
    def is_blocked_or_duplicate(title: str, subject: str, hook: str, prior: List[str]) -> Tuple[bool, str]:
        blob = norm(" ".join([title, subject, hook]))
        for b in COMPETITOR_AND_CLICHE_BLOCKLIST:
            if b in blob:
                return True, "blocklist:" + b
        t, s = norm(title), norm(subject)
        for p in prior:
            pn = norm(p)
            if not pn:
                continue
            if difflib.SequenceMatcher(None, t, pn).ratio() >= 0.52:
                return True, "similar:" + p[:40]
            if s and len(s) > 3 and (s == pn or s in pn.split(" | ")):
                return True, "subject:" + p[:40]
        return False, ""


# ----------------------------------------------------------------------------
# Groq LLM client
# ----------------------------------------------------------------------------
def strip_fences(text: str) -> str:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    a, b = t.find("{"), t.rfind("}")
    return t[a:b + 1] if a != -1 and b > a else t


class GroqLLMClient:
    GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
    OR_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, cfg: Config, cf: Optional["CloudflareWorkersAIClient"] = None):
        self.cfg, self.cf = cfg, cf
        self._cooldowns: Dict[str, float] = {}
        self._last = 0.0
        self.last_model = ""

    def _throttle(self, min_gap_sec: float = 2.0) -> None:
        wait = min_gap_sec - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()

    def _is_model_available(self, m: str) -> bool:
        return time.time() >= self._cooldowns.get(m, 0)

    def _mark_model_error(self, m: str, err: str) -> None:
        if re.search(r"404|model_not_found|decommission", err, re.I):
            self._cooldowns[m] = float("inf")
        elif re.search(r"429|rate", err, re.I):
            self._cooldowns[m] = time.time() + 65
        else:
            self._cooldowns[m] = time.time() + 20
        log.warning("model %s on cooldown: %s", m, err[:80])

    def _call_chat_completions(self, endpoint: str, api_key: str, model: str, messages: List[Dict[str, Any]],
                               temperature: float = 0.7, json_mode: bool = True, extra_headers: Optional[Dict[str, str]] = None,
                               reasoning: bool = False, max_tokens: int = 6000) -> str:
        self._throttle()
        headers = {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}
        headers.update(extra_headers or {})
        payload: Dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if reasoning:
            payload["reasoning_effort"] = "high"
        for attempt in range(3):
            r = requests.post(endpoint, headers=headers, json=payload, timeout=60)
            if r.status_code == 400 and "reasoning_effort" in payload:
                payload.pop("reasoning_effort")
                continue
            if r.status_code == 429 and attempt == 0:
                ra = float(r.headers.get("retry-after", "5") or 5)
                time.sleep(min(ra, 10))
                continue
            if r.status_code >= 400:
                raise RuntimeError("HTTP %d %s" % (r.status_code, r.text[:160]))
            return r.json()["choices"][0]["message"]["content"] or ""
        raise RuntimeError("HTTP 429 rate limited")

    def _validate(self, raw: str, schema: Type[BaseModel]) -> BaseModel:
        return model_from_dict(schema, json.loads(strip_fences(raw)))

    def generate_structured_json(self, prompt: str, schema_cls: Type[BaseModel], temperature: float = 0.7,
                                 system: str = NICHE_DNA_PROMPT) -> BaseModel:
        full = prompt + "\n\nReturn ONLY one JSON object matching this JSON schema:\n" + json.dumps(model_json_schema(schema_cls))
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": full}]
        attempts: List[Tuple[str, str, str, Dict[str, str]]] = [(self.GROQ_URL, self.cfg.groq_key, m, {}) for m in self.cfg.groq_chain]
        if self.cfg.openrouter_key:
            attempts += [(self.OR_URL, self.cfg.openrouter_key, m, {"HTTP-Referer": "https://github.com", "X-Title": "OneTypoAway"})
                         for m in DEFAULT_OPENROUTER_FREE_CHAIN]
        for ep, key, model, hdr in attempts:
            if not self._is_model_available(model):
                continue
            try:
                raw = self._call_chat_completions(ep, key, model, msgs, temperature, True, hdr, reasoning=model.startswith("openai/gpt-oss"))
                try:
                    res = self._validate(raw, schema_cls)
                except Exception as verr:
                    fix = msgs + [{"role": "assistant", "content": raw[:6000]},
                                  {"role": "user", "content": "Invalid: %s\nReturn corrected JSON only." % str(verr)[:900]}]
                    raw = self._call_chat_completions(ep, key, model, fix, 0.15, True, hdr)
                    res = self._validate(raw, schema_cls)
                self.last_model = model
                return res
            except Exception as ex:
                self._mark_model_error(model, str(ex))
        if self.cf:
            for model in ("@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"):
                try:
                    raw = self.cf.generate_json_fallback(full, system, model)
                    res = self._validate(raw, schema_cls)
                    self.last_model = model
                    return res
                except Exception as ex:
                    log.warning("CF LLM %s failed: %s", model, str(ex)[:80])
        raise RuntimeError("All LLM backends failed")

    def analyze_contact_sheet_vision(self, b64_jpeg: str, prompt: str, schema_cls: Type[BaseModel]) -> BaseModel:
        content = [{"type": "text", "text": prompt + "\n\nReturn ONLY JSON matching:\n" + json.dumps(model_json_schema(schema_cls))},
                   {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64_jpeg}}]
        err = ""
        for model in ("meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"):
            try:
                raw = self._call_chat_completions(self.GROQ_URL, self.cfg.groq_key, model, [{"role": "user", "content": content}], 0.2, True)
                return self._validate(raw, schema_cls)
            except Exception as ex:
                err = str(ex)
        raise RuntimeError(err)


# ----------------------------------------------------------------------------
# Cloudflare Workers AI client
# ----------------------------------------------------------------------------
def ffmpeg_to_wav(src: Path, dst: Path, af: str = "") -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if af:
        cmd += ["-af", af]
    cmd += ["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst)]
    run(cmd)


class CloudflareWorkersAIClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.base = "https://api.cloudflare.com/client/v4/accounts/%s/ai/run/" % cfg.cf_account
        self.hdr = {"Authorization": "Bearer " + cfg.cf_token}

    def _post_with_retry(self, model_id: str, json_body: Optional[dict] = None, data: Optional[bytes] = None,
                         content_type: Optional[str] = None, files: Optional[dict] = None) -> requests.Response:
        last = ""
        for attempt in range(4):
            try:
                headers = dict(self.hdr)
                if content_type:
                    headers["Content-Type"] = content_type
                r = requests.post(self.base + model_id, headers=headers, json=json_body, data=data, files=files, timeout=120)
                if r.status_code in (429, 500, 502, 503, 504):
                    last = "HTTP %d" % r.status_code
                    time.sleep(min(2 ** attempt + secrets.SystemRandom().random(), 20))
                    continue
                if r.status_code >= 400:
                    raise RuntimeError("HTTP %d %s" % (r.status_code, r.text[:120]))
                return r
            except requests.RequestException as ex:
                last = type(ex).__name__
                time.sleep(min(2 ** attempt, 20))
        raise RuntimeError("Cloudflare %s failed: %s" % (model_id, last))

    @staticmethod
    def _audio_bytes(r: requests.Response) -> bytes:
        ct = r.headers.get("content-type", "")
        if "json" in ct:
            j = r.json()
            res = j.get("result", j)
            b64 = res.get("audio") or res.get("data") if isinstance(res, dict) else None
            if not b64:
                raise RuntimeError("no audio in JSON")
            return base64.b64decode(b64)
        return r.content

    def synthesize_speech(self, text: str, persona: str, output_wav: Path) -> None:
        cast = VOICE_CASTING_MAP.get(persona, VOICE_CASTING_MAP["NARRATOR"])
        tmp = output_wav.with_suffix(".src")
        try:
            r = self._post_with_retry("@cf/deepgram/aura-2-en", json_body={"text": text, "speaker": cast["speaker"], "encoding": "mp3"})
            tmp.write_bytes(self._audio_bytes(r))
        except Exception as ex:
            log.warning("Aura-2 failed (%s), using edge-tts", str(ex)[:80])
            self._edge_tts(text, cast["edge"], tmp)
        st = cast["semitones"]
        af = "silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse"
        if st:
            f = 2 ** (st / 12.0)
            af += ",asetrate=%d,aresample=48000,atempo=%.5f" % (int(48000 * f), 1 / f)
        ffmpeg_to_wav(tmp, output_wav, "aresample=48000," + af if st else af)
        tmp.unlink(missing_ok=True)

    @staticmethod
    def _edge_tts(text: str, voice: str, out: Path) -> None:
        import asyncio
        import edge_tts

        async def go():
            await edge_tts.Communicate(text, voice).save(str(out))
        asyncio.run(go())

    def align_words(self, master_wav: Path, timed_segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        try:
            r = self._post_with_retry("@cf/deepgram/nova-3", data=master_wav.read_bytes(), content_type="audio/wav")
            j = r.json()
            res = j.get("result", j)
            chans = (res.get("results") or res).get("channels") or []
            words = chans[0]["alternatives"][0]["words"]
            out = [{"word": w.get("punctuated_word") or w.get("word"), "start": float(w["start"]), "end": float(w["end"])} for w in words]
            if len(out) >= 20:
                return out
        except Exception as ex:
            log.warning("Nova-3 alignment failed: %s", str(ex)[:80])
        return self.syllable_alignment(timed_segments)

    @staticmethod
    def syllable_alignment(segs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        def syl(w: str) -> int:
            return max(1, len(re.findall(r"[aeiouy]+", w.lower())))
        out = []
        for s in segs:
            words = s["text"].split()
            if not words:
                continue
            wts = [syl(w) + (1.5 if re.search(r"[.,!?;:]$", w) else 0) for w in words]
            tot, t = sum(wts), s["start"]
            for w, wt in zip(words, wts):
                d = (s["end"] - s["start"]) * wt / tot
                out.append({"word": w, "start": t, "end": t + d})
                t += d
        return out

    def generate_image(self, prompt: str, seed: int, output_path: Path, palette: Optional[Dict[str, str]] = None,
                       primary: Optional[str] = None) -> str:
        full = prompt.strip() + ". " + FULL_BLEED_STYLE_SUFFIX
        chain = [primary or self.cfg.cf_image_model, "@cf/black-forest-labs/flux-1-schnell",
                 "@cf/black-forest-labs/flux-2-klein-9b", "@cf/stabilityai/stable-diffusion-xl-base-1.0"]
        seen = []
        for model in [m for m in chain if not (m in seen or seen.append(m))]:
            try:
                if "flux-2" in model:
                    files = {"prompt": (None, full), "width": (None, "1024"), "height": (None, "576"),
                             "steps": (None, str(self.cfg.cf_image_steps)), "seed": (None, str(seed))}
                    r = self._post_with_retry(model, files=files)
                elif "flux-1" in model:
                    r = self._post_with_retry(model, json_body={"prompt": full[:2000], "steps": min(8, max(4, self.cfg.cf_image_steps)), "seed": seed})
                else:
                    r = self._post_with_retry(model, json_body={"prompt": full[:1500], "width": 1024, "height": 576, "seed": seed})
                ct = r.headers.get("content-type", "")
                raw = base64.b64decode((r.json().get("result") or r.json())["image"]) if "json" in ct else r.content
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                self._fit_save(img, output_path)
                return model
            except Exception as ex:
                log.warning("image model %s failed: %s", model, str(ex)[:90])
        self._fit_save(self._procedural_plate(seed, palette or CURATED_COLOR_PALETTES["wall_street_midnight_gold"]), output_path)
        return "pillow_procedural"

    @staticmethod
    def _fit_save(img: Image.Image, path: Path) -> None:
        tw, th = W, H
        s = max(tw / img.width, th / img.height)
        img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
        l, t = (img.width - tw) // 2, (img.height - th) // 2
        img.crop((l, t, l + tw, t + th)).save(path, "PNG")

    @staticmethod
    def _procedural_plate(seed: int, pal: Dict[str, str]) -> Image.Image:
        rnd = np.random.RandomState(seed % (2 ** 31))
        c = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
        top, bot, rim, acc = np.array(c(pal["sky"])), np.array(c(pal["shadow"])), c(pal["rim"]), c(pal["accent"])
        ys = np.linspace(0, 1, H)[:, None, None]
        arr = (top * (1 - ys) + (bot + 40) * ys) * np.ones((H, W, 3))
        img = Image.fromarray(np.clip(arr + 30, 0, 255).astype("uint8"))
        d = ImageDraw.Draw(img)
        for _ in range(14):
            x, w, h = rnd.randint(0, W), rnd.randint(80, 260), rnd.randint(200, 760)
            d.rectangle([x, H - h, x + w, H], fill=tuple(int(v) for v in (np.array(c(pal["mid"])) * rnd.uniform(0.5, 1.0))), outline=(9, 9, 12), width=5)
        d.ellipse([W // 2 - 220, 120, W // 2 + 220, 560], outline=rim, width=14)
        d.ellipse([W // 2 - 90, 250, W // 2 + 90, 430], fill=acc, outline=(9, 9, 12), width=8)
        return img

    def generate_json_fallback(self, prompt: str, system: str, model: str) -> str:
        r = self._post_with_retry(model, json_body={"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                                                    "max_tokens": 4000, "temperature": 0.6})
        j = r.json().get("result", {})
        if isinstance(j, dict):
            if j.get("response"):
                return j["response"] if isinstance(j["response"], str) else json.dumps(j["response"])
            ch = j.get("choices")
            if ch:
                return ch[0]["message"]["content"]
        raise RuntimeError("empty CF LLM response")



# ----------------------------------------------------------------------------
# Niche story engine
# ----------------------------------------------------------------------------
class NicheStoryEngine:
    def __init__(self, llm: GroqLLMClient):
        self.llm = llm

    @staticmethod
    def roll_random_topic_seeds(count: int = 2) -> List[Dict[str, str]]:
        rng = secrets.SystemRandom()
        pil = rng.sample(sorted(NICHE_SUB_PILLARS), count)
        eras = rng.sample(HISTORICAL_ERAS, count)
        regs = rng.sample(TIER1_REGIONS, count)
        twists = rng.sample(TWIST_ARCHETYPES, count)
        roles = rng.sample(PROTAGONIST_ROLES, count)
        return [dict(pillar=pil[i], era=eras[i], region=regs[i], twist=twists[i], protagonist=roles[i],
                     nonce=secrets.token_hex(8)) for i in range(count)]

    def select_original_topic(self, seed: Dict[str, str], prior: List[str], custom_topic: str = "") -> StoryCandidate:
        prior_txt = "; ".join(prior[:60]) or "none"
        if custom_topic.strip():
            p = ("Build ONE verifiable real-world story candidate about: %s\nPillar letter: %s. Fill every field; scores 0-100." %
                 (custom_topic, seed["pillar"]))
            cand = self._single(p)
            cand.pillar = seed["pillar"]
            return cand
        prompt = (
            "Nonce %s. Propose 8 obscure, verifiable, factually grounded real-world stories matching:\n"
            "- Sub-pillar %s: %s\n- Era: %s\n- Region: %s\n- Narrative twist: %s\n- Protagonist archetype: %s\n"
            "Score each 0-100 on hook_score (0-3s visual dollar hook), escalation_score (doubter tension), payoff_score "
            "('You see,' reveal brilliance), visual_staging_score (3D staging clarity), and overall_score.\n"
            "hook_opening is 8-14 words, present tense, drops straight into a physical action plus exact dollar stakes.\n"
            "Do NOT use any story already covered or on this exclusion list: %s\nBlocklist: %s."
            % (seed["nonce"], seed["pillar"], NICHE_SUB_PILLARS[seed["pillar"]], seed["era"], seed["region"], seed["twist"],
               seed["protagonist"], prior_txt, ", ".join(COMPETITOR_AND_CLICHE_BLOCKLIST[:30]))
        )
        batch = self.llm.generate_structured_json(prompt, TopicProposalBatch, temperature=0.95)
        ok: List[StoryCandidate] = []
        for c in batch.candidates:  # type: ignore[attr-defined]
            bad, why = GitHubHistoryClient.is_blocked_or_duplicate(c.title_concept, c.company_or_subject, c.hook_opening, prior)
            if bad:
                log.info("reject candidate %s (%s)", c.title_concept, why)
                continue
            if c.overall_score >= 84:
                c.pillar, c.era, c.region = seed["pillar"], seed["era"], seed["region"]
                ok.append(c)
        if not ok:
            pool = [c for c in batch.candidates if not GitHubHistoryClient.is_blocked_or_duplicate(c.title_concept, c.company_or_subject, c.hook_opening, prior)[0]]  # type: ignore[attr-defined]
            if not pool:
                raise RuntimeError("no usable story candidates")
            ok = sorted(pool, key=lambda c: -c.overall_score)[:3]
        return secrets.SystemRandom().choice(ok)

    def _single(self, prompt: str) -> StoryCandidate:
        return self.llm.generate_structured_json(prompt, StoryCandidate, temperature=0.6)  # type: ignore[return-value]

    def write_script(self, cand: StoryCandidate) -> EpisodeScriptPackage:
        feedback = ""
        best: Optional[EpisodeScriptPackage] = None
        for attempt in range(3):
            prompt = (
                "Write a YouTube Short script for this true story:\n%s\n\n"
                "RULES: 175-225 spoken words TOTAL across segments (count carefully). Vivid present-tense cinema narration. "
                "Forbidden openers: 'Did you know', 'In today's video', 'Welcome back', 'Have you ever wondered', 'History is full of', \"Let's talk about\".\n"
                "14-24 segments. beat_role values in order: hook (first 8-14 words = micro-trigger + dollar stakes), context (include the doubter's mocking line), "
                "twist_setup, escalation (rhythmic countdown with numbers), climax_reversal (a segment starting exactly 'You see,' with one plain everyday analogy), "
                "payoff (ironic final dollar tally), resolution (one-sentence takeaway that loops to the hook).\n"
                "Include 2-4 short in-character lines (3-12 words) using non-NARRATOR speakers from: EXEC_VILLAIN, WISE_EXPERT, HERO_UNDERDOG, WOMAN_SHARP, ROOKIE_YOUTH. "
                "Other segments speaker NARRATOR. Text is clean spoken English only (no stage directions, asterisks, emoji). "
                "emotion one of urgent, mocking, tense, revelatory, ironic, calm. pause_after_sec 0.12-0.30, and 0.55 on the segment right before 'You see,'.\n"
                "characters: 1-3 with persona (a speaker key) and a canonical visual_anchor (clothing, silhouette, hair, glasses, props) reused verbatim in image prompts.\n"
                "color_palette_id one of: %s. bpm 96-118. slug lowercase-hyphen. historical_context one factual sentence.\n%s"
                % (json.dumps(model_to_dict(cand)), ", ".join(CURATED_COLOR_PALETTES), feedback)
            )
            sc: EpisodeScriptPackage = self.llm.generate_structured_json(prompt, EpisodeScriptPackage, temperature=0.8)  # type: ignore[assignment]
            problems = self._check(sc)
            best = sc
            if not problems:
                break
            feedback = "\nPREVIOUS ATTEMPT FAILED: " + "; ".join(problems) + ". Fix all of these."
            log.info("script retry: %s", problems)
        assert best is not None
        self._normalize(best)
        return best

    @staticmethod
    def _wc(sc: EpisodeScriptPackage) -> int:
        return sum(len(s.text.split()) for s in sc.segments)

    def _check(self, sc: EpisodeScriptPackage) -> List[str]:
        p = []
        wc = self._wc(sc)
        if not 175 <= wc <= 225:
            p.append("word count %d not in 175-225" % wc)
        if not any(s.text.strip().lower().startswith("you see") for s in sc.segments):
            p.append("missing 'You see,' segment")
        if sum(1 for s in sc.segments if s.speaker != "NARRATOR") < 2:
            p.append("need at least 2 non-narrator lines")
        missing = [b for b in BEATS if not any(s.beat_role == b for s in sc.segments)]
        if missing:
            p.append("missing beats %s" % missing)
        return p

    @staticmethod
    def _normalize(sc: EpisodeScriptPackage) -> None:
        if sc.color_palette_id not in CURATED_COLOR_PALETTES:
            sc.color_palette_id = "wall_street_midnight_gold"
        sc.bpm = max(96, min(118, sc.bpm))
        for i, s in enumerate(sc.segments):
            s.index = i
            if s.speaker not in VOICE_CASTING_MAP:
                s.speaker = "NARRATOR"
            if s.beat_role not in BEATS:
                s.beat_role = "context"
            s.text = re.sub(r"[*_#\[\]]", "", s.text).strip()
            s.pause_after_sec = max(0.12, min(0.65, s.pause_after_sec))
            if s.text.lower().startswith("you see") and i > 0:
                sc.segments[i - 1].pause_after_sec = max(0.55, sc.segments[i - 1].pause_after_sec)
        sc.slug = re.sub(r"[^a-z0-9-]+", "-", sc.slug.lower()).strip("-") or "episode"


# ----------------------------------------------------------------------------
# Shot director planner (embedded skill: shot-director)
# ----------------------------------------------------------------------------
BEAT_LEN = {"hook": 2.0, "context": 2.8, "twist_setup": 2.5, "escalation": 1.6, "climax_reversal": 1.2, "payoff": 2.9, "resolution": 2.9}
SHOT_SIZES = ["ECU", "CU", "MCU", "MS", "MLS", "WS", "EWS"]
ANGLES = ["eye_level", "low_angle_heroic", "high_angle_pit", "dutch_tension", "birds_eye_overhead"]
BEAT_CUES = {"hook": "bass_impact_twist", "context": "knock_or_tap", "twist_setup": "tension_riser", "escalation": "coin_clink",
             "climax_reversal": "bass_impact_twist", "payoff": "triumph_chime", "resolution": "triumph_chime"}
PILLAR_CUE = {"A": "alarm_ping", "B": "cash_register", "C": "gavel_slam", "D": "alarm_ping", "E": "thunder_or_storm", "F": "coin_clink"}
PILLAR_PROP = {"A": "warning_beacons", "B": "gold_coins", "C": "floating_docs", "D": "stock_bars", "E": "sparks_embers", "F": "gold_coins"}
MOVE_BY_BEAT = {
    "hook": ["dolly_push_in", "crane_rise_reveal", "zoom_in_optical"],
    "context": ["truck_left", "truck_right", "pan_right", "orbit_arc_left", "parallax_depth_drift"],
    "twist_setup": ["orbit_arc_right", "pedestal_up", "dolly_push_in", "pan_left"],
    "escalation": ["handheld_tension", "whip_pan_transition", "low_track_chase", "dolly_push_in", "truck_right"],
    "climax_reversal": ["dolly_zoom_vertigo", "dolly_push_in", "handheld_tension"],
    "payoff": ["crane_rise_reveal", "orbit_arc_right", "dolly_pull_out"],
    "resolution": ["overhead_pullback", "dolly_pull_out", "parallax_depth_drift"],
}


class ShotDirectorPlanner:
    def __init__(self, llm: GroqLLMClient):
        self.llm = llm

    def build_shot_plan(self, script: EpisodeScriptPackage, timed: List[Dict[str, Any]], total_audio_sec: float) -> ShotDirectorPlan:
        target = total_audio_sec + 1.20
        beat_sec = 60.0 / script.bpm
        prompt = (
            "Direct this Short as a stylized 3D cartoon. Script segments (with beat roles): %s\nCharacters: %s\n"
            "Create 8-10 reusable plates (plate_01..plate_10; prompt = vivid scene incl. character visual_anchor strings, no text in image) and a POOL of 28 shots "
            "covering all 7 beats in order (hook 3, context 4, twist_setup 4, escalation 8, climax_reversal 3, payoff 3, resolution 3). "
            "Each shot: six layers (subject_and_action concrete blocking, shot_size one of %s, scale_reference REQUIRED for WS/EWS, angle_and_height one of %s, lens_mm 24/35/50/85, "
            "camera_move one of %s with start_frame_pose, end_frame_pose, speed_curve smooth/linear/discrete/bezier, holds, screen_direction L_TO_R or R_TO_L). "
            "prop_type one of %s; character_morph_state neutral/shock/triumph/intense; light_color_hex #RRGGBB; crowd_count 0-4; editorial_callout max 22 UPPERCASE chars on only 3 shots (e.g. '$185M LOST'), else ''. "
            "sound_cut_cue one of %s or none. story_time_span = real-world duration of the event. screen_time_sec=%.2f, bpm=%d. Palette: %s. Times can be 0 (retimed later)."
            % (json.dumps([{"i": s["index"], "beat": s["beat_role"], "text": s["text"]} for s in timed]),
               json.dumps([model_to_dict(c) for c in script.characters]), SHOT_SIZES, ANGLES, sorted(SEALED_CAMERA_MOVES),
               PROP_TYPES, SFX_KEYS, target, script.bpm, script.color_palette_id)
        )
        try:
            plan: ShotDirectorPlan = self.llm.generate_structured_json(prompt, ShotDirectorPlan, temperature=0.7)  # type: ignore[assignment]
        except Exception as ex:
            log.warning("LLM shot plan failed (%s); deterministic plan", str(ex)[:80])
            plan = ShotDirectorPlan(story_time_span="unspecified", plates=[], shots=[])
        plan = self._enforce_invariants(plan, script, timed, target, script.bpm, CURATED_COLOR_PALETTES[script.color_palette_id]["rim"])
        return plan

    def _enforce_invariants(self, plan: ShotDirectorPlan, script: EpisodeScriptPackage, timed: List[Dict[str, Any]],
                            target: float, bpm: int, default_light: str) -> ShotDirectorPlan:
        pal = CURATED_COLOR_PALETTES[script.color_palette_id]
        anchors = " ".join(c.visual_anchor for c in script.characters)
        plates = plan.plates[:10]
        while len(plates) < 8:
            n = len(plates) + 1
            plates.append(PlateSpec(plate_id="plate_%02d" % n, prompt="Dramatic scene for '%s', %s, moment %d of the story, palette %s" % (script.title, anchors, n, script.color_palette_id), seed_offset=n * 17))
        for i, p in enumerate(plates):
            p.plate_id = "plate_%02d" % (i + 1)
        ids = [p.plate_id for p in plates]
        pool: Dict[str, List[ShotSpec]] = {b: [] for b in BEATS}
        for sh in plan.shots:
            if sh.beat_role in pool:
                pool[sh.beat_role].append(sh)
        # beat windows from measured voice timeline
        windows: List[Tuple[str, float, float]] = []
        for b in BEATS:
            segs = [s for s in timed if s["beat_role"] == b]
            if segs:
                windows.append((b, min(s["start"] for s in segs), max(s["end"] for s in segs)))
        if not windows:
            windows = [("context", 0.0, target)]
        bounds: List[Tuple[str, float, float]] = []
        for i, (b, s, e) in enumerate(windows):
            bs = 0.0 if i == 0 else s
            be = target if i == len(windows) - 1 else windows[i + 1][1]
            bounds.append((b, bs, be))
        shots: List[ShotSpec] = []
        rng = secrets.SystemRandom()
        ysee = next((s["start"] for s in timed if s["text"].lower().startswith("you see")), None)
        for b, bs, be in bounds:
            n = max(1, int(round((be - bs) / BEAT_LEN[b])))
            edges = [bs + (be - bs) * k / n for k in range(n + 1)]
            for k in range(n):
                src = pool[b][k % len(pool[b])] if pool[b] else ShotSpec(beat_role=b)
                sh = ShotSpec(**model_to_dict(src))
                sh.beat_role = b
                sh.start_sec, sh.end_sec = edges[k], edges[k + 1]
                shots.append(sh)
        # beat-grid snapping for non-dialogue boundaries
        dlg = [(s["start"], s["end"]) for s in timed if s["speaker"] != "NARRATOR"]
        beat = 60.0 / bpm
        for i in range(1, len(shots)):
            t = shots[i].start_sec
            if any(a - 0.05 <= t <= b + 0.05 for a, b in dlg):
                continue
            snapped = round(t / beat) * beat
            if abs(snapped - t) <= 0.18 and snapped - shots[i - 1].start_sec >= 0.85 and (i + 1 >= len(shots) or shots[i].end_sec - snapped >= 0.85):
                shots[i].start_sec = snapped
        for i in range(len(shots) - 1):
            shots[i].end_sec = shots[i + 1].start_sec
        shots[0].start_sec, shots[-1].end_sec = 0.0, target
        # per-shot normalization
        callouts = [i for i, s in enumerate(shots) if s.editorial_callout.strip()]
        keep = set(callouts[:4]) if len(callouts) >= 2 else set()
        dirs = ["L_TO_R", "R_TO_L"]
        used_moves: List[str] = []
        for i, sh in enumerate(shots):
            sh.shot_index = i
            if sh.plate_id not in ids:
                sh.plate_id = ids[i % len(ids)]
            if sh.camera_move not in SEALED_CAMERA_MOVES:
                opts = MOVE_BY_BEAT[sh.beat_role]
                sh.camera_move = opts[i % len(opts)]
            if sh.camera_move == "dolly_zoom_vertigo" and sh.beat_role not in ("climax_reversal", "escalation"):
                sh.camera_move = "dolly_push_in"
            if used_moves and used_moves[-1] == sh.camera_move:
                opts = [m for m in MOVE_BY_BEAT[sh.beat_role] if m != sh.camera_move]
                sh.camera_move = opts[i % len(opts)] if opts else sh.camera_move
            used_moves.append(sh.camera_move)
            if sh.shot_size not in SHOT_SIZES:
                sh.shot_size = "MS"
            if sh.shot_size in ("WS", "EWS") and not sh.scale_reference.strip():
                sh.scale_reference = "tiny human silhouette dwarfed by towering set architecture"
            if sh.angle_and_height not in ANGLES:
                sh.angle_and_height = "eye_level"
            if sh.lens_mm not in (24, 35, 50, 85):
                sh.lens_mm = 35
            if sh.speed_curve not in ("smooth", "linear", "discrete", "bezier"):
                sh.speed_curve = "smooth"
            sh.screen_direction = sh.screen_direction if sh.screen_direction in dirs else dirs[(i // 3) % 2]
            if sh.prop_type not in PROP_TYPES:
                sh.prop_type = PILLAR_PROP.get(script.pillar, "dust_motes") if sh.beat_role in ("escalation", "climax_reversal") else "dust_motes"
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", sh.light_color_hex or ""):
                sh.light_color_hex = default_light if sh.beat_role != "escalation" else pal["accent"]
            sh.crowd_count = max(0, min(4, sh.crowd_count))
            sh.character_morph_state = sh.character_morph_state if sh.character_morph_state in ("neutral", "shock", "triumph", "intense") else "neutral"
            if sh.beat_role == "climax_reversal" and sh.character_morph_state == "neutral":
                sh.character_morph_state = "shock"
            if sh.beat_role in ("payoff", "resolution") and sh.character_morph_state == "neutral":
                sh.character_morph_state = "triumph"
            sh.editorial_callout = sh.editorial_callout.strip().upper()[:22] if i in keep else ""
            if sh.sound_cut_cue not in SFX_KEYS:
                sh.sound_cut_cue = "none"
            sh.subject_and_action = sh.subject_and_action or "Protagonist at the center of the %s moment" % sh.beat_role
            sh.start_frame_pose = sh.start_frame_pose or "focal subject framed in the thirds"
            sh.end_frame_pose = sh.end_frame_pose or "focal subject held, depth parallax shifted"
            sh.holds = sh.holds or "focal prop"
        # Frame 0: always a poster frame (no fades); anchor the one held stillness beat before 'You see,'
        shots[0].camera_move = "dolly_push_in" if shots[0].camera_move == "static_hold" else shots[0].camera_move
        if ysee is not None:
            idx = min(range(len(shots)), key=lambda k: abs(shots[k].end_sec - ysee))
            shots[idx].camera_move, shots[idx].speed_curve = "static_hold", "linear"
        else:
            cl = [s for s in shots if s.beat_role == "climax_reversal"]
            if cl:
                cl[0].camera_move = "static_hold"
        # anchored SFX >= 70% of transitions
        want = int(math.ceil(len(shots) * 0.7))
        have = sum(1 for s in shots if s.sound_cut_cue != "none")
        for i, sh in enumerate(shots):
            if have >= want:
                break
            if sh.sound_cut_cue == "none":
                cue = PILLAR_CUE[script.pillar] if sh.beat_role == "escalation" and i % 2 else BEAT_CUES[sh.beat_role]
                if sh.camera_move == "whip_pan_transition":
                    cue = "whoosh_transition"
                sh.sound_cut_cue = cue
                have += 1
        if ysee is not None:
            ri = min(range(len(shots)), key=lambda k: abs(shots[k].start_sec - (ysee - 1.0)))
            shots[ri].sound_cut_cue = "tension_riser"
        plan.plates, plan.shots, plan.bpm, plan.screen_time_sec = plates, shots, bpm, target
        plan.story_time_span = plan.story_time_span or "unspecified"
        return plan



# ----------------------------------------------------------------------------
# Three.js r186 stage (embedded skill: threejs-animation)
# ----------------------------------------------------------------------------
STAGE_HTML_TEMPLATE = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>stage</title>
<style>
html,body{margin:0;padding:0;background:#0b0b10;overflow:hidden;width:1920px;height:1080px}
canvas{display:block;width:1920px;height:1080px}
#callout{position:absolute;top:64px;left:72px;right:72px;font:800 56px/1.1 "DejaVu Sans",Arial,sans-serif;color:#fff;
 letter-spacing:1px;pointer-events:none;display:none}
#callout span{display:inline-block;background:rgba(9,9,12,.80);padding:10px 26px;border-left:12px solid #F59E0B;border-radius:6px}
</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.186.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.186.0/examples/jsm/"}}</script>
<script>window.__MANIFEST__ = __MANIFEST__; window.__STAGE_ERRORS__ = []; window.__SCENE_READY__ = false;
window.addEventListener("error", e => window.__STAGE_ERRORS__.push(String(e.message)));</script>
</head><body><canvas id="c" width="1920" height="1080"></canvas><div id="callout"><span id="calloutText"></span></div>
<script type="module">
import * as THREE from "three";
import * as SkeletonUtils from "three/addons/utils/SkeletonUtils.js";

const M = window.__MANIFEST__;
const safe = !!M.safeMode;
const err = (m) => window.__STAGE_ERRORS__.push(String(m));
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById("c"), antialias: !safe, preserveDrawingBuffer: true, powerPreference: "high-performance" });
renderer.setPixelRatio(1);
renderer.setSize(1920, 1080, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;

const scene = new THREE.Scene();
scene.background = new THREE.Color(M.palette.sky);
const camera = new THREE.PerspectiveCamera(42, 1920 / 1080, 0.1, 120);
camera.name = "cam";
camera.position.set(0, 0, 9.5);
scene.add(camera);

const P = Object.fromEntries(Object.entries(M.palette).map(([k, v]) => [k, new THREE.Color(v)]));

// ---- lighting rig
const keyLight = new THREE.DirectionalLight(P.rim, 2.1); keyLight.name = "keyLight"; keyLight.position.set(4.5, 7.5, 6.0); scene.add(keyLight);
const hemi = new THREE.HemisphereLight(P.sky, P.shadow, 1.35); scene.add(hemi);
const rim = new THREE.PointLight(P.accent, 3.2, 30, 1.4); rim.position.set(-3.6, 2.2, 4.0); scene.add(rim);

// ---- full-bleed depth planes
const bg = new THREE.Mesh(new THREE.PlaneGeometry(44.0, 24.8, 12, 12), new THREE.MeshBasicMaterial({ color: 0xffffff }));
bg.name = "bgPlane"; bg.position.z = -12.0; bg.frustumCulled = false; scene.add(bg);
const mid = new THREE.Mesh(new THREE.PlaneGeometry(26.0, 14.6, 8, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.28, depthWrite: false }));
mid.name = "midPlane"; mid.position.z = -5.5; mid.frustumCulled = false; scene.add(mid);

// ---- volumetric god-ray overlay (child of camera so it always covers the frustum)
const overlayUniforms = { uTime: { value: 0 }, uTint: { value: P.rim.clone().multiplyScalar(0.7) }, uAccent: { value: P.accent.clone() }, uPulse: { value: 0 } };
let overlay = null;
if (!safe) {
  overlay = new THREE.Mesh(new THREE.PlaneGeometry(14, 8),
    new THREE.ShaderMaterial({
      uniforms: overlayUniforms, transparent: true, depthWrite: false, depthTest: false,
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: "uniform float uTime; uniform vec3 uTint; uniform vec3 uAccent; uniform float uPulse; varying vec2 vUv;" +
        "void main(){ float dist = length((vUv - 0.5) * vec2(1.12, 0.92)); float vig = smoothstep(0.52, 0.88, dist) * 0.28;" +
        "float ray = sin((vUv.x * 8.5 + vUv.y * 3.2) - uTime * 0.85) * 0.5 + 0.5;" +
        "float rayMask = smoothstep(0.70, 1.0, ray) * (1.0 - vUv.y * 0.85) * (0.07 + 0.04 * uPulse);" +
        "gl_FragColor = vec4(mix(uTint, uAccent, rayMask * 4.5), clamp(vig + rayMask, 0.0, 0.38)); }"
    }));
  overlay.position.z = -6.2; overlay.frustumCulled = false; overlay.renderOrder = 10; camera.add(overlay);
}

// ---- cel-shading helpers
const gradientMap = new THREE.DataTexture(new Uint8Array([75, 165, 255]), 3, 1, THREE.RedFormat);
gradientMap.minFilter = THREE.NearestFilter; gradientMap.magFilter = THREE.NearestFilter; gradientMap.needsUpdate = true;
function makeInkOutlinedMesh(geometry, colorHex, outlineScale = 1.055) {
  const g = new THREE.Group();
  const core = new THREE.Mesh(geometry, new THREE.MeshToonMaterial({ color: colorHex, gradientMap }));
  const outline = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: 0x09090c, side: THREE.BackSide }));
  outline.scale.setScalar(outlineScale);
  core.frustumCulled = false; outline.frustumCulled = false; g.frustumCulled = false;
  g.add(outline); g.add(core);
  return { group: g, core, outline };
}

// ---- procedural prop systems
const props = {};
const rnd = (() => { let s = 1234567; return () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296; })();
function propGroup(name) { const g = new THREE.Group(); g.name = "props_" + name; g.visible = false; g.frustumCulled = false; scene.add(g); props[name] = g; return g; }
{
  const g = propGroup("gold_coins");
  for (let i = 0; i < 18; i++) {
    const geo = new THREE.CylinderGeometry(0.28, 0.28, 0.06, 24); geo.rotateX(Math.PI / 2);
    const o = makeInkOutlinedMesh(geo, P.accent.getHex()); o.group.userData = { x: (rnd() - 0.5) * 10, z: 0.6 + rnd() * 2.4, ph: i / 18, sp: 0.5 + rnd() * 0.4 }; g.add(o.group);
  }
}
{
  const g = propGroup("stock_bars");
  for (let i = 0; i < 12; i++) {
    const o = makeInkOutlinedMesh(new THREE.BoxGeometry(0.42, 1, 0.3), i % 3 === 0 ? 0xef4444 : 0x10b981);
    o.core.material.transparent = true; o.core.material.opacity = 0.85;
    o.group.userData = { x: -5.4 + i * 0.9, ph: rnd() * 6.28 }; o.group.position.z = 1.2; g.add(o.group);
  }
}
{
  const g = propGroup("pillars");
  for (const sx of [-1, 1]) {
    const o = makeInkOutlinedMesh(new THREE.CylinderGeometry(0.62, 0.7, 9.0, 20), 0x8b7e74);
    o.group.position.set(sx * 6.9, -0.4, 0.5); g.add(o.group);
  }
}
const sparkN = safe ? 40 : 110;
function pointCloud(n, size, color, zr) {
  const geo = new THREE.BufferGeometry(); const pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { pos[i * 3] = (rnd() - 0.5) * 14; pos[i * 3 + 1] = (rnd() - 0.5) * 8; pos[i * 3 + 2] = zr[0] + rnd() * (zr[1] - zr[0]); }
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size, color, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }));
  pts.frustumCulled = false; pts.userData = { base: pos.slice(), zr }; return pts;
}
{ const g = propGroup("sparks_embers"); g.add(pointCloud(sparkN, 0.09, P.rim.getHex(), [-2, 8])); }
{
  const g = propGroup("floating_docs");
  for (let i = 0; i < 8; i++) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1.0, 1.3), new THREE.MeshToonMaterial({ color: 0xf5e6c8, side: THREE.DoubleSide, gradientMap }));
    m.frustumCulled = false; m.userData = { x: -5 + i * 1.4, y: (rnd() - 0.5) * 3, z: -1 + rnd() * 3, ph: rnd() * 6.28 }; g.add(m);
  }
}
{
  const g = propGroup("warning_beacons");
  for (const sx of [-1, 1]) {
    const m = new THREE.Mesh(new THREE.ConeGeometry(1.6, 7, 24, 1, true), new THREE.MeshBasicMaterial({ color: P.accent, transparent: true, opacity: 0.18, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }));
    m.position.set(sx * 5.6, 3.2, 0.5); m.frustumCulled = false; m.userData = { sx }; g.add(m);
  }
}
{ const g = propGroup("dust_motes"); g.add(pointCloud(safe ? 60 : 140, 0.06, 0xffd98a, [-3, 6])); }

// ---- articulated character rig with hand-authored morph targets
function buildRig() {
  const rig = new THREE.Group(); rig.name = "SubjectCharacterRig"; rig.frustumCulled = false;
  const torso = makeInkOutlinedMesh(new THREE.BoxGeometry(1.1, 1.5, 0.6), P.mid.getHex()); torso.core.name = "Torso"; torso.group.position.y = -0.2; rig.add(torso.group);
  const hgeo = new THREE.SphereGeometry(0.5, 20, 14);
  const base = hgeo.attributes.position, breath = new Float32Array(base.count * 3), shock = new Float32Array(base.count * 3);
  for (let i = 0; i < base.count; i++) {
    const x = base.getX(i), y = base.getY(i), z = base.getZ(i);
    breath[i * 3] = x * 1.04; breath[i * 3 + 1] = y * 1.03; breath[i * 3 + 2] = z * 1.04;
    shock[i * 3] = x * 1.12; shock[i * 3 + 1] = y * 1.28; shock[i * 3 + 2] = z * 1.12;
  }
  hgeo.morphAttributes.position = [new THREE.BufferAttribute(breath, 3), new THREE.BufferAttribute(shock, 3)];
  const head = makeInkOutlinedMesh(hgeo, P.skin.getHex()); head.core.name = "Head"; head.group.name = "HeadGrp"; head.group.position.y = 0.95;
  head.core.updateMorphTargets(); head.core.morphTargetDictionary = { breath: 0, shock: 1 };
  head.outline.updateMorphTargets(); head.outline.morphTargetDictionary = head.core.morphTargetDictionary; head.outline.morphTargetInfluences = head.core.morphTargetInfluences;
  rig.add(head.group);
  const la = makeInkOutlinedMesh(new THREE.BoxGeometry(0.28, 1.1, 0.28), P.mid.getHex()); la.core.name = "LeftArm"; la.group.position.set(-0.78, -0.2, 0); rig.add(la.group);
  const ra = makeInkOutlinedMesh(new THREE.BoxGeometry(0.28, 1.1, 0.28), P.mid.getHex()); ra.core.name = "RightArm"; ra.group.position.set(0.78, -0.2, 0); rig.add(ra.group);
  const jaw = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.12, 0.1), new THREE.MeshBasicMaterial({ color: 0x1a0d0d })); jaw.name = "JawMouth"; jaw.position.set(0, -0.2, 0.47); jaw.frustumCulled = false;
  head.group.add(jaw);
  rig.userData = { torso: torso.core, head: head.core, jaw };
  rig.traverse(o => { o.frustumCulled = false; });
  return rig;
}
const mainChar = buildRig(); mainChar.scale.setScalar(0.85); mainChar.position.set(-3.6, -0.2, 3.0); scene.add(mainChar);
const crowd = [];
for (let i = 0; i < 4; i++) {
  const c = SkeletonUtils.clone(mainChar); c.scale.setScalar(0.7); c.position.set(-4.8 + i * 3.2, -0.6, -1.5); c.visible = false;
  c.traverse(o => { o.frustumCulled = false; }); scene.add(c); crowd.push(c);
}

// ---- keyframe compiler (22 sealed moves)
const EASE = { smooth: t => t * t * (3 - 2 * t), linear: t => t, discrete: t => (t < 0.5 ? 0 : 1), bezier: t => t * t * t * (t * (6 * t - 15) + 10) };
const LENS = { 24: 1.12, 35: 1.0, 50: 0.88, 85: 0.7 };
function computeMoveKeyframes(shot, dur) {
  const mv = M.moves[shot.camera_move] || M.moves.static_hold;
  const p0 = mv.p0.slice(), p1 = mv.p1.slice(), e0 = (mv.e0 || [0, 0, 0]).slice(), e1 = (mv.e1 || [0, 0, 0]).slice();
  let f0 = mv.fov0, f1 = mv.fov1;
  if (Math.abs(p1[2] - p0[2]) > 0.01 && f0 !== f1 && shot.camera_move !== "dolly_zoom_vertigo") err("dolly/zoom confusion in " + shot.camera_move);
  if (f0 === f1) { f0 *= LENS[shot.lens_mm] || 1; f1 = f0; }
  const a = shot.angle_and_height;
  const dy = a === "low_angle_heroic" ? -0.35 : a === "high_angle_pit" ? 0.4 : a === "birds_eye_overhead" ? 0.9 : 0;
  const dx = a === "low_angle_heroic" ? 0.03 : a === "high_angle_pit" ? -0.04 : a === "birds_eye_overhead" ? -0.1 : 0;
  const roll = a === "dutch_tension" ? 0.055 : 0;
  p0[1] += dy; p1[1] += dy; e0[0] += dx; e1[0] += dx; e0[2] += roll; e1[2] += roll;
  if (shot.screen_direction === "R_TO_L") { p0[0] *= -1; p1[0] *= -1; e0[1] *= -1; e1[1] *= -1; }
  const ease = EASE[shot.speed_curve] || EASE.smooth, N = 5, times = [], pos = [], quat = [], fov = [];
  const q = new THREE.Quaternion(), eu = new THREE.Euler();
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1), u = ease(t); times.push(dur * t);
    for (let k = 0; k < 3; k++) pos.push(p0[k] + (p1[k] - p0[k]) * u);
    eu.set(e0[0] + (e1[0] - e0[0]) * u, e0[1] + (e1[1] - e0[1]) * u, e0[2] + (e1[2] - e0[2]) * u);
    q.setFromEuler(eu); quat.push(q.x, q.y, q.z, q.w);
    fov.push(f0 + (f1 - f0) * u);
  }
  return { times, pos, quat, fov };
}
function interpFor(mode) {
  if (mode === "linear") return THREE.InterpolateLinear;
  if (mode === "discrete") return THREE.InterpolateDiscrete;
  if (mode === "bezier" && typeof THREE.InterpolateBezier !== "undefined") return THREE.InterpolateBezier;
  return THREE.InterpolateSmooth;
}
function vecTrack(name, times, values, mode) {
  const tr = new THREE.VectorKeyframeTrack(name, times, values, interpFor(mode));
  if (mode === "bezier" && typeof THREE.InterpolateBezier !== "undefined") {
    const inT = [], outT = [];
    for (let i = 0; i < times.length; i++) for (let k = 0; k < 3; k++) { inT.push(0, 0); outT.push(0, 0); }
    tr.settings = { inTangents: new Float32Array(inT), outTangents: new Float32Array(outT) };
  }
  return tr;
}
function checkClip(clip, label) { clip.optimize(); if (!clip.validate()) err("clip invalid: " + label); return clip; }

let mixCam = null, mixScn = null, curShot = -1, lastPlate = null;
const textures = {};
function shotIndexAt(t) { const S = M.shots; for (let i = 0; i < S.length; i++) if (t >= S[i].start_sec && t < S[i].end_sec) return i; return S.length - 1; }

function enterShot(i) {
  if (mixCam) { mixCam.stopAllAction(); mixCam.uncacheRoot(camera); }
  if (mixScn) { mixScn.stopAllAction(); mixScn.uncacheRoot(mainChar.userData.torso); mixScn.uncacheRoot(scene); }
  const sh = M.shots[i], dur = Math.max(0.5, sh.end_sec - sh.start_sec), kf = computeMoveKeyframes(sh, dur);
  const mode = sh.speed_curve;
  const camClip = new THREE.AnimationClip("cam_" + i, dur, [
    vecTrack(".position", kf.times, kf.pos, mode),
    new THREE.QuaternionKeyframeTrack(".quaternion", kf.times, kf.quat, mode === "discrete" ? THREE.InterpolateDiscrete : THREE.InterpolateSmooth),
    new THREE.NumberKeyframeTrack(".fov", kf.times, kf.fov, THREE.InterpolateSmooth)]);
  checkClip(camClip, "cam " + i);
  mixCam = new THREE.AnimationMixer(camera);
  const a = mixCam.clipAction(camClip); a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; a.play();
  const swayW = sh.camera_move === "handheld_tension" ? 1.0 : sh.camera_move === "static_hold" ? 0.0 : 0.35;
  if (swayW > 0) {
    const st = [0, dur * 0.25, dur * 0.5, dur * 0.75, dur];
    const sway = new THREE.AnimationClip("sway_" + i, dur, [new THREE.VectorKeyframeTrack(".position", st, [0, 0, 0, 0.03, 0.02, 0, 0, 0.03, 0, -0.03, 0.01, 0, 0, 0, 0])]);
    THREE.AnimationUtils.makeClipAdditive(sway);
    const sa = mixCam.clipAction(sway); sa.blendMode = THREE.AdditiveAnimationBlendMode; sa.setEffectiveWeight(swayW); sa.setLoop(THREE.LoopOnce, 1); sa.clampWhenFinished = true; sa.play();
  }
  const lc = new THREE.Color(sh.light_color_hex);
  const tracks = [
    new THREE.NumberKeyframeTrack("midPlane.material.opacity", [0, dur], [0.18, 0.34]),
    new THREE.ColorKeyframeTrack("keyLight.color", [0, dur], [P.rim.r, P.rim.g, P.rim.b, lc.r, lc.g, lc.b])];
  for (const name of Object.keys(props)) tracks.push(new THREE.BooleanKeyframeTrack("props_" + name + ".visible", [0], [name === sh.prop_type]));
  const ms = sh.character_morph_state;
  const shockV = ms === "shock" ? [0, 1] : ms === "intense" ? [0.2, 0.55] : [0, 0];
  const breathV = ms === "triumph" ? [0.3, 0.85] : [0.1, 0.5];
  tracks.push(new THREE.NumberKeyframeTrack("Head.morphTargetInfluences[shock]", [0, dur], shockV));
  tracks.push(new THREE.NumberKeyframeTrack("Head.morphTargetInfluences[breath]", [0, dur], breathV));
  const scnClip = checkClip(new THREE.AnimationClip("scn_" + i, dur, tracks), "scene " + i);
  mixScn = new THREE.AnimationMixer(scene);
  const sa2 = mixScn.clipAction(scnClip); sa2.setLoop(THREE.LoopOnce, 1); sa2.clampWhenFinished = true; sa2.play();
  const tex = textures[sh.plate_id];
  if (tex && lastPlate !== sh.plate_id) { bg.material.map = tex; mid.material.map = tex; bg.material.needsUpdate = true; mid.material.needsUpdate = true; lastPlate = sh.plate_id; }
  mainChar.visible = !!sh.has_character_rig;
  mainChar.position.x = sh.screen_direction === "R_TO_L" ? 3.6 : -3.6;
  crowd.forEach((c, k) => { c.visible = k < sh.crowd_count; });
  const co = document.getElementById("callout");
  if (sh.editorial_callout) { document.getElementById("calloutText").textContent = sh.editorial_callout; co.style.display = "block"; } else co.style.display = "none";
  curShot = i;
}

const beatSec = 60 / M.bpm;
window.__RENDER_FRAME__ = (t) => {
  const i = shotIndexAt(t);
  if (i !== curShot) enterShot(i);
  const sh = M.shots[i], local = Math.min(Math.max(t - sh.start_sec, 0), Math.max(0.01, sh.end_sec - sh.start_sec) - 1e-4);
  mixCam.setTime(local); mixScn.setTime(local);
  camera.updateProjectionMatrix();
  mid.position.x = -camera.position.x * 0.22; mid.position.y = -camera.position.y * 0.18;
  // procedural voice-reactive motion strictly AFTER the mixers
  const amp = M.amp[Math.min(M.amp.length - 1, Math.floor(t * 30))] || 0;
  mainChar.userData.jaw.scale.y = THREE.MathUtils.damp(mainChar.userData.jaw.scale.y, 0.4 + amp * 1.6, 30, 1 / 30);
  mainChar.userData.head.parent.rotation.z = Math.sin(t * 2.1) * 0.03 + amp * 0.04;
  const beatPulse = Math.pow(Math.max(0, Math.cos(2 * Math.PI * t / beatSec)), 4);
  rim.intensity = 3.2 * (0.85 + 0.15 * beatPulse);
  overlayUniforms.uTime.value = t; overlayUniforms.uPulse.value = beatPulse;
  animateProps(t, sh);
  renderer.render(scene, camera);
  return true;
};
function animateProps(t, sh) {
  const g = props[sh.prop_type]; if (!g) return;
  if (sh.prop_type === "gold_coins") g.children.forEach(c => { const u = c.userData; const k = (t * u.sp + u.ph) % 1; c.position.set(u.x, -3.6 + k * 7.6, u.z); c.rotation.y = t * 3 + u.ph * 6; });
  else if (sh.prop_type === "stock_bars") g.children.forEach((c, i) => { const u = c.userData; const h = 0.8 + 2.2 * (0.5 + 0.5 * Math.sin(t * 1.6 + u.ph)) * (sh.beat_role === "payoff" ? 1.4 : 1); c.scale.y = h; c.position.set(u.x, -2.4 + h / 2, 1.2); });
  else if (sh.prop_type === "floating_docs") g.children.forEach(c => { const u = c.userData; c.position.set(u.x + Math.sin(t * 0.7 + u.ph) * 0.5, u.y + Math.sin(t * 0.9 + u.ph) * 0.4, u.z); c.rotation.set(0.3 * Math.sin(t + u.ph), 0.5 * Math.cos(t * 0.8 + u.ph), 0.25 * Math.sin(t * 0.6 + u.ph)); });
  else if (sh.prop_type === "warning_beacons") g.children.forEach(c => { c.rotation.z = c.userData.sx * (0.5 + 0.35 * Math.sin(t * 3.2)); c.material.opacity = 0.12 + 0.1 * Math.abs(Math.sin(t * 3.2)); });
  else if (sh.prop_type === "sparks_embers" || sh.prop_type === "dust_motes") {
    const pts = g.children[0], a = pts.geometry.attributes.position, b = pts.userData.base, z0 = pts.userData.zr[0], z1 = pts.userData.zr[1], sp = sh.prop_type === "sparks_embers" ? 2.4 : 0.25;
    for (let i = 0; i < a.count; i++) {
      a.array[i * 3 + 2] = z0 + ((b[i * 3 + 2] - z0 + t * sp) % (z1 - z0));
      a.array[i * 3 + 1] = b[i * 3 + 1] + Math.sin(t * 0.8 + i) * 0.15;
    }
    a.needsUpdate = true;
  }
}

// ---- load plates, then signal readiness
const loader = new THREE.TextureLoader();
Promise.all(M.plates.map(p => new Promise((res) => loader.load(p.file, tx => {
  tx.colorSpace = THREE.SRGBColorSpace; tx.minFilter = THREE.LinearMipmapLinearFilter; tx.generateMipmaps = true; textures[p.plate_id] = tx; res();
}, undefined, () => { err("missing texture " + p.file); res(); }))))
  .then(() => {
    enterShot(0); window.__RENDER_FRAME__(0);
    window.__SCENE_READY__ = true;
    if (new URLSearchParams(location.search).get("preview") === "1") {
      const timer = new THREE.Timer(); timer.connect(document);
      renderer.setAnimationLoop((ts) => { timer.update(ts); window.__RENDER_FRAME__(timer.getElapsed() % M.duration); });
    }
  });
</script></body></html>
'''


class ThreeJSStageBuilder:
    def build_stage_html(self, workspace_dir: Path, plan: ShotDirectorPlan, palette_id: str, plate_files: Dict[str, str],
                         amp_envelope: List[float], safe_mode: bool = False) -> Path:
        pal = CURATED_COLOR_PALETTES[palette_id]
        manifest = {
            "palette": pal, "bpm": plan.bpm, "duration": plan.screen_time_sec, "safeMode": safe_mode,
            "moves": SEALED_CAMERA_MOVES, "shots": [model_to_dict(s) for s in plan.shots],
            "plates": [{"plate_id": pid, "file": fn} for pid, fn in plate_files.items()],
            "amp": [round(float(a), 3) for a in amp_envelope],
        }
        blob = json.dumps(manifest).replace("</", "<\\/")
        out = workspace_dir / "stage.html"
        out.write_text(STAGE_HTML_TEMPLATE.replace("__MANIFEST__", blob), encoding="utf-8")
        return out


# ----------------------------------------------------------------------------
# Playwright render harness (embedded skill: webapp-testing)
# ----------------------------------------------------------------------------
class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a: Any) -> None:
        pass

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/health"):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            super().do_GET()


class PlaywrightRenderHarness:
    CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist",
                   "--no-sandbox", "--disable-dev-shm-usage", "--enable-unsafe-swiftshader"]

    @contextlib.contextmanager
    def _local_server(self, directory: Path):
        handler = functools.partial(_QuietHandler, directory=str(directory))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            self._wait_for_server(server.server_address[1])
            yield server.server_address[1]
        finally:
            server.shutdown()
            server.server_close()
            th.join(timeout=5)

    @staticmethod
    def _wait_for_server(port: int) -> None:
        end = time.time() + 15
        while time.time() < end:
            try:
                if requests.get("http://127.0.0.1:%d/health" % port, timeout=2).status_code == 200:
                    return
            except requests.RequestException:
                time.sleep(0.3)
        raise RuntimeError("local stage server did not start")

    def render_video_stream(self, workspace_dir: Path, duration_sec: float, raw_video_out: Path, contact_sheet_out: Path) -> None:
        if sync_playwright is None:
            raise RuntimeError("playwright is not installed")
        total = int(math.ceil(duration_sec * FPS))
        errors: List[str] = []
        with self._local_server(workspace_dir) as port, sync_playwright() as pw:
            browser = ctx = page = ff = None
            try:
                browser = pw.chromium.launch(headless=True, args=self.CHROME_ARGS)
                ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
                page = ctx.new_page()
                page.on("console", lambda m: errors.append("console:" + m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
                page.goto("http://127.0.0.1:%d/stage.html" % port, wait_until="load", timeout=60000)
                page.wait_for_load_state("networkidle", timeout=60000)
                page.wait_for_function("window.__SCENE_READY__ === true", timeout=60000)
                stage_errs = page.evaluate("window.__STAGE_ERRORS__")
                if errors or stage_errs:
                    raise RuntimeError("stage errors: %s" % (errors + list(stage_errs))[:4])
                self._reconnaissance(page, duration_sec, contact_sheet_out)
                ff = subprocess.Popen(
                    ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "-",
                     "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(raw_video_out)],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                for f in range(total):
                    page.evaluate("(t) => window.__RENDER_FRAME__(t)", f / float(FPS))
                    ff.stdin.write(page.screenshot(type="jpeg", quality=94))
                    if f % 300 == 0:
                        log.info("rendered frame %d/%d", f, total)
                if errors:
                    raise RuntimeError("runtime errors during capture: %s" % errors[:3])
            finally:
                if ff is not None:
                    with contextlib.suppress(Exception):
                        ff.stdin.close()
                    ff.wait(timeout=180)
                    if ff.returncode not in (0, None):
                        raise RuntimeError("ffmpeg encode failed: %s" % (ff.stderr.read().decode()[-300:] if ff.stderr else ""))
                for obj in (page, ctx, browser):
                    with contextlib.suppress(Exception):
                        if obj is not None:
                            obj.close()

    @staticmethod
    def _reconnaissance(page: Any, duration_sec: float, sheet_out: Path) -> None:
        tiles = []
        for pct in (0.0, 0.2, 0.4, 0.6, 0.8, 0.99):
            t = duration_sec * pct
            page.evaluate("(t) => window.__RENDER_FRAME__(t)", t)
            img = Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=88))).convert("RGB")
            a = np.asarray(img.convert("L"), dtype=np.float32)
            if a.mean() <= 14.0 or a.std() <= 14.0:
                raise RuntimeError("reconnaissance: blank probe at %.1fs (mean %.1f std %.1f)" % (t, a.mean(), a.std()))
            tile = img.resize((480, 270))
            ImageDraw.Draw(tile).text((8, 8), "%d%% %.1fs" % (pct * 100, t), fill=(255, 255, 0))
            tiles.append(tile)
        sheet = Image.new("RGB", (480 * 3, 270 * 2))
        for i, tl in enumerate(tiles):
            sheet.paste(tl, ((i % 3) * 480, (i // 3) * 270))
        sheet.save(sheet_out, quality=86)
        page.evaluate("() => window.__RENDER_FRAME__(0)")



# ----------------------------------------------------------------------------
# Audio DSP, procedural BGM/SFX, ASS subtitles, FFmpeg mastering
# ----------------------------------------------------------------------------
SR = 48000


def write_wav(path: Path, stereo: np.ndarray) -> None:
    a = np.clip(stereo, -1, 1)
    pcm = (a * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        ch, raw = w.getnchannels(), w.readframes(w.getnframes())
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return a.reshape(-1, ch) if ch == 2 else np.repeat(a.reshape(-1, 1), 2, axis=1)


def _lowpass(x: np.ndarray, hz: float, order: int = 3) -> np.ndarray:
    if sp_signal is not None:
        b, a = sp_signal.butter(order, hz / (SR / 2), btype="low")
        return sp_signal.lfilter(b, a, x)
    k = max(1, int(SR / hz))
    return np.convolve(x, np.ones(k) / k, mode="same")


def _bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    if sp_signal is not None:
        b, a = sp_signal.butter(2, [lo / (SR / 2), hi / (SR / 2)], btype="band")
        return sp_signal.lfilter(b, a, x)
    return x


def _tt(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def _sweep(f0: float, f1: float, sec: float, curve: float = 1.0) -> np.ndarray:
    t = _tt(sec)
    f = f0 + (f1 - f0) * (t / sec) ** curve
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _noise(sec: float, seed: int = 7) -> np.ndarray:
    return np.random.RandomState(seed).uniform(-1, 1, int(sec * SR))


SFX_GEN = {
    "whoosh_transition": lambda: (0.5 * _bandpass(_noise(0.28), 400, 5000) + 0.5 * _sweep(260, 1200, 0.28)) * np.sin(np.pi * _tt(0.28) / 0.28) ** 2,
    "bass_impact_twist": lambda: (_sweep(112, 36, 0.65) * np.exp(-_tt(0.65) * 5) + 0.35 * _noise(0.65) * np.exp(-_tt(0.65) * 60)),
    "cash_register": lambda: (np.sin(2 * np.pi * 2400 * _tt(0.6)) + 0.8 * np.sin(2 * np.pi * 4800 * _tt(0.6))) * np.exp(-_tt(0.6) * 7) * 0.4 + 0.3 * _noise(0.6, 3) * np.exp(-_tt(0.6) * 80),
    "gavel_slam": lambda: _sweep(145, 58, 0.5) * np.exp(-_tt(0.5) * 9) + 0.5 * _bandpass(_noise(0.5, 5), 1200, 4000) * np.exp(-_tt(0.5) * 40),
    "alarm_ping": lambda: np.concatenate([np.sin(2 * np.pi * 1480 * _tt(0.12)) * np.hanning(int(0.12 * SR)), np.zeros(int(0.06 * SR)), np.sin(2 * np.pi * 1480 * _tt(0.12)) * np.hanning(int(0.12 * SR))]) * 0.6,
    "knock_or_tap": lambda: np.sin(2 * np.pi * 240 * _tt(0.18)) * np.exp(-_tt(0.18) * 28),
    "tension_riser": lambda: (_sweep(140, 520, 1.1, 2.0) * 0.7 + 0.3 * _lowpass(_noise(1.1, 9), 2500)) * (_tt(1.1) / 1.1) ** 2,
    "thunder_or_storm": lambda: _lowpass(_noise(0.95, 11), 180) * 6.0 * np.exp(-_tt(0.95) * 2.2),
    "triumph_chime": lambda: sum(np.sin(2 * np.pi * f * _tt(0.85)) for f in (587, 740, 880)) / 3 * np.exp(-_tt(0.85) * 3.5),
}
# simpler, clearer coin_clink (the lambda above is replaced to avoid padding gymnastics)
def _coin() -> np.ndarray:
    out = np.zeros(int(0.6 * SR))
    for f, d in ((3150, 0.0), (5420, 0.05), (3150, 0.11)):
        s = np.sin(2 * np.pi * f * _tt(0.4)) * np.exp(-_tt(0.4) * 9) * 0.5
        i = int(d * SR)
        out[i:i + len(s)] += s[:len(out) - i]
    return out


SFX_GEN["coin_clink"] = _coin


class AudioAndMasteringEngine:
    def assemble_voice_timeline(self, seg_wavs: List[Path], segments: List[DialogueSegment], master_out: Path,
                                total_video_sec: float = 0.0) -> Tuple[List[Dict[str, Any]], List[float]]:
        rng = secrets.SystemRandom()
        chunks, timed, cursor = [], [], 0
        for i, (wp, seg) in enumerate(zip(seg_wavs, segments)):
            a = read_wav(wp)
            start = cursor / SR
            chunks.append(a)
            cursor += len(a)
            end = cursor / SR
            nxt = segments[i + 1] if i + 1 < len(segments) else None
            if nxt is None:
                gap = 0.0
            elif nxt.text.lower().startswith("you see"):
                gap = rng.uniform(0.50, 0.62)
            elif nxt.speaker != seg.speaker or seg.speaker != "NARRATOR":
                gap = rng.uniform(0.19, 0.24)
            else:
                gap = rng.uniform(0.12, 0.17)
            if gap:
                chunks.append(np.zeros((int(gap * SR), 2), dtype=np.float32))
                cursor += int(gap * SR)
            timed.append(dict(index=seg.index, text=seg.text, speaker=seg.speaker, beat_role=seg.beat_role, start=start, end=end))
        master = np.concatenate(chunks, axis=0)
        peak = float(np.max(np.abs(master))) or 1.0
        master = master / peak * 0.88
        write_wav(master_out, master)
        mono = master.mean(axis=1)
        n = int(math.ceil(((len(mono) / SR) + 1.2 + 1) * FPS))
        hop = SR // FPS
        env = np.zeros(n)
        for k in range(min(n, len(mono) // hop)):
            seg = mono[k * hop:(k + 1) * hop]
            env[k] = float(np.sqrt(np.mean(seg ** 2)))
        env = env / (env.max() or 1.0)
        return timed, env.tolist()

    def synthesize_bgm(self, duration_sec: float, bpm: int, out_wav: Path, climax_sec: float) -> None:
        n = int(duration_sec * SR)
        mono = np.zeros(n)
        bar = 240.0 / bpm
        beat = 60.0 / bpm
        chords = {"Dm": (73.42, 87.31, 110.0), "Bb": (58.27, 73.42, 87.31), "C": (65.41, 82.41, 98.0), "A": (55.0, 69.30, 82.41), "D": (73.42, 92.50, 110.0)}
        prog = ["Dm", "Bb", "C", "A"]
        for b in range(int(math.ceil(duration_sec / bar))):
            s0 = int(b * bar * SR)
            ln = min(int(bar * SR), n - s0)
            if ln <= 0:
                break
            t = np.arange(ln) / SR
            name = "D" if b * bar > duration_sec * 0.85 else prog[b % 4]
            seg = np.zeros(ln)
            for f in chords[name]:
                for h, amp in ((1, 1.0), (2, 0.5), (3, 0.25)):
                    seg += amp * np.sin(2 * np.pi * f * 2 * h * t) * 0.12
            seg += 0.5 * np.sin(2 * np.pi * chords[name][0] * t)
            ramp = int(0.08 * SR)
            env = np.ones(ln)
            if ln > 2 * ramp:
                env[:ramp] = np.linspace(0, 1, ramp)
                env[-ramp:] = np.linspace(1, 0, ramp)
            mono[s0:s0 + ln] += seg * env
        for k in range(int(duration_sec / beat)):
            down = (k % 4 == 0)
            f0, f1 = (95.0, 42.0) if down else (78.0, 48.0)
            m = int(0.35 * SR)
            t = np.arange(m) / SR
            f = f1 + (f0 - f1) * np.exp(-t * 22)
            hit = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * (0.55 if down else 0.3)
            i = int(k * beat * SR)
            mono[i:i + m] += hit[:max(0, n - i)]
        cs = max(2.0, min(climax_sec, duration_sec - 3))
        tp = [0, cs - 1.05, cs - 1.0, cs, cs + 0.05, duration_sec - 1.25, duration_sec]
        ap = [0.62, 1.0, 0.14, 0.14, 0.96, 0.96, 0.0]
        order = np.argsort(tp)
        curve = np.interp(np.arange(n) / SR, np.array(tp)[order], np.array(ap)[order])
        mono *= curve
        mono = mono / (np.max(np.abs(mono)) or 1) * 0.6
        left, right = mono, np.roll(mono, int(0.008 * SR))
        write_wav(out_wav, np.stack([left, right], axis=1))

    def synthesize_sfx_timeline(self, plan: ShotDirectorPlan, out_wav: Path, duration_sec: float) -> int:
        n = int(duration_sec * SR)
        mix = np.zeros((n, 2))
        anchored = 0
        for sh in plan.shots:
            if sh.sound_cut_cue not in SFX_GEN:
                continue
            s = np.asarray(SFX_GEN[sh.sound_cut_cue](), dtype=np.float64)
            s = s / (np.max(np.abs(s)) or 1) * 0.7
            i = int(sh.start_sec * SR)
            m = min(len(s), n - i)
            if m <= 0:
                continue
            mix[i:i + m, 0] += s[:m]
            mix[i:i + m, 1] += s[:m]
            anchored += 1
        peak = np.max(np.abs(mix)) or 1
        write_wav(out_wav, mix / max(1.0, peak / 0.9))
        return anchored

    def generate_ass_subtitles(self, words: List[Dict[str, Any]], out_ass: Path, max_words: int = 4, margin_lr: int = 140,
                               fontsize: int = 58) -> List[List[Dict[str, Any]]]:
        chunks: List[List[Dict[str, Any]]] = []
        cur: List[Dict[str, Any]] = []
        for w in words:
            cur.append(w)
            txt = " ".join(x["word"] for x in cur)
            if len(cur) >= max_words or re.search(r"[.!?;:,]$", w["word"]) and len(cur) >= 2 or len(txt) > 18 and len(cur) >= 2:
                chunks.append(cur)
                cur = []
        if cur:
            if len(cur) == 1 and chunks and len(chunks[-1]) < max_words:
                chunks[-1].extend(cur)
            elif len(cur) == 1 and chunks and len(chunks[-1]) == max_words:
                moved = chunks[-1].pop()
                chunks.append([moved] + cur)
            else:
                chunks.append(cur)

        def ts(x: float) -> str:
            cs = int(round(x * 100))
            return "%d:%02d:%02d.%02d" % (cs // 360000, cs // 6000 % 60, cs // 100 % 60, cs % 100)

        head = (
            "[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 0\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Default,DejaVu Sans,%d,&H004DD8FF,&H004DD8FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,3,2,%d,%d,72,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n" % (fontsize, margin_lr, margin_lr))
        lines = []
        for i, c in enumerate(chunks):
            st = c[0]["start"]
            en = c[-1]["end"]
            if i + 1 < len(chunks):
                en = min(max(en, st + 0.25), chunks[i + 1][0]["start"] + 0.02)
            txt = " ".join(x["word"] for x in c).replace("{", "").replace("}", "").upper()
            lines.append("Dialogue: 0,%s,%s,Default,,0,0,0,,{\\fscx92\\fscy92\\t(0,80,\\fscx100\\fscy100)}%s" % (ts(st), ts(max(en, st + 0.2)), txt))
        out_ass.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
        return chunks

    def master_final_mp4(self, raw_video: Path, voice_wav: Path, bgm_wav: Path, sfx_wav: Path, ass_path: Path, final_mp4: Path,
                         total_sec: float) -> None:
        ass_e = str(ass_path).replace("\\", "/").replace(":", "\\:")
        fc = ("[1:a]apad=whole_dur=%.3f,asplit=2[vmain][vsc];[2:a]volume=-14dB[b];"
              "[b][vsc]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=280[bd];[3:a]volume=-6dB[s];"
              "[vmain][bd][s]amix=inputs=3:duration=longest:dropout_transition=2[mix];"
              "[mix]loudnorm=I=-14:TP=-1.5:LRA=11[aout];[0:v]ass='%s'[vout]" % (total_sec, ass_e))
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_video), "-i", str(voice_wav), "-i", str(bgm_wav), "-i", str(sfx_wav),
             "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
             "-shortest", str(final_mp4)])


# ----------------------------------------------------------------------------
# Frame-by-frame inspector
# ----------------------------------------------------------------------------
class FrameByFrameVideoInspector:
    FW, FH = 284, 160

    def inspect_every_frame(self, mp4: Path, expected_fps: int = 30) -> Dict[str, Any]:
        size = self.FW * self.FH * 3
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", "scale=%d:%d" % (self.FW, self.FH), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        prev = None
        total = f0_mean = f0_std = 0
        black: List[Tuple[int, float]] = []
        white: List[int] = []
        frozen: List[Tuple[int, int]] = []
        run_start, run_len, edge_ok, cap_ok = 0, 0, 0, 0
        y0, y1 = int(self.FH * 0.78), int(self.FH * 0.94)
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            fr = np.frombuffer(buf, dtype=np.uint8).reshape(self.FH, self.FW, 3).astype(np.float32)
            gray = fr.mean(axis=2)
            m, s = float(gray.mean()), float(gray.std())
            if total == 0:
                f0_mean, f0_std = m, s
            if m < 8.0 or s < 7.0:
                black.append((total, total / expected_fps))
            if m > 248.0 and s < 10.0:
                white.append(total)
            if prev is not None:
                d = float(np.abs(fr - prev).mean())
                if d < 0.15:
                    if run_len == 0:
                        run_start = total
                    run_len += 1
                else:
                    if run_len > 48:
                        frozen.append((run_start, run_len))
                    run_len = 0
            prev = fr
            edge = np.concatenate([gray[:6].ravel(), gray[-6:].ravel(), gray[:, :11].ravel(), gray[:, -11:].ravel()])
            if edge.mean() > 6.0:
                edge_ok += 1
            band = fr[y0:y1]
            yellow = (band[..., 0] > 200) & (band[..., 1] > 170) & (band[..., 2] < 140)
            if int(yellow.sum()) >= 4:
                cap_ok += 1
            total += 1
        proc.stdout.close()
        proc.wait()
        if run_len > 48:
            frozen.append((run_start, run_len))
        total = max(total, 1)
        edge_ratio, cap_ratio = edge_ok / total, cap_ok / total
        f0_ok = f0_mean >= 14.0 and f0_std >= 14.0
        issues = []
        if not f0_ok:
            issues.append("frame0_dark")
        if black:
            issues.append("black_frames:%d" % len(black))
        if white:
            issues.append("white_strobe:%d" % len(white))
        if frozen:
            issues.append("frozen_runs:%d" % len(frozen))
        if edge_ratio < 0.80:
            issues.append("border_detected")
        if cap_ratio < 0.55:
            issues.append("captions_not_visible")
        return dict(total_frames_checked=total, frame_0_ok=f0_ok, frame_0_mean=round(f0_mean, 1), frame_0_std=round(f0_std, 1),
                    black_frame_count=len(black), white_strobe_count=len(white), frozen_run_count=len(frozen),
                    max_frozen_run_frames=max([r[1] for r in frozen] or [0]), full_frame_edge_ratio=round(edge_ratio, 3),
                    full_frame_ok=edge_ratio >= 0.80, caption_visibility_ratio=round(cap_ratio, 3),
                    passed=f0_ok and not black and not frozen and not white and edge_ratio >= 0.80, issues=issues)


# ----------------------------------------------------------------------------
# watch skill: scene-aware multimodal audit
# ----------------------------------------------------------------------------
class VideoWatchAuditor:
    def __init__(self, llm: GroqLLMClient):
        self.llm = llm

    @staticmethod
    def _frame_at(mp4: Path, t: float, out: Path) -> bool:
        try:
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "%.3f" % t, "-i", str(mp4), "-frames:v", "1", "-vf", "scale=512:-2", str(out)])
            return out.exists()
        except subprocess.CalledProcessError:
            return False

    def _scene_times(self, mp4: Path, work: Path) -> List[float]:
        txt = work / "scene.txt"
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", "select='eq(n,0)+gt(scene,0.28)',metadata=print:file=%s" % txt,
                            "-an", "-f", "null", "-"], check=True, capture_output=True)
            ts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", txt.read_text())]
        except Exception:
            ts = []
        return sorted(set([0.0] + ts))[:24]

    def _volume(self, mp4: Path) -> Dict[str, float]:
        r = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True)
        mean = re.search(r"mean_volume:\s*(-?[0-9.]+)", r.stderr)
        mx = re.search(r"max_volume:\s*(-?[0-9.]+)", r.stderr)
        return {"mean": float(mean.group(1)) if mean else -91.0, "max": float(mx.group(1)) if mx else -91.0}

    def watch_and_audit(self, mp4: Path, script: EpisodeScriptPackage, frame_audit: Dict[str, Any], work_dir: Path) -> Tuple[WatchAndReaAuditResult, str, Dict[str, float]]:
        dur = ffprobe_duration(mp4)
        times = self._scene_times(mp4, work_dir)
        if len(times) < 6:
            times = sorted(set(times + [dur * p for p in (0, 0.15, 0.30, 0.45, 0.60, 0.75, 0.90, 0.98)]))
        kept: List[Tuple[float, Image.Image]] = []
        prev_small = None
        for i, t in enumerate(times):
            p = work_dir / ("w_%02d.jpg" % i)
            if not self._frame_at(mp4, t, p):
                continue
            img = Image.open(p).convert("RGB")
            small = np.asarray(img.resize((16, 16)), dtype=np.float32)
            if prev_small is not None and float(np.abs(small - prev_small).mean()) < 6.0:
                continue
            kept.append((t, img))
            prev_small = small
        if len(kept) > 12:
            idx = np.linspace(0, len(kept) - 1, 12).astype(int)
            kept = [kept[i] for i in idx]
        sheet = Image.new("RGB", (512 * 4, 288 * 3), (0, 0, 0))
        for i, (t, img) in enumerate(kept):
            tile = img.resize((512, 288))
            ImageDraw.Draw(tile).text((10, 10), "%02d:%02d" % (int(t) // 60, int(t) % 60), fill=(255, 255, 0))
            sheet.paste(tile, ((i % 4) * 512, (i // 4) * 288))
        sheet_path = work_dir / "watch_contact_sheet.jpg"
        sheet.save(sheet_path, quality=86)
        vol = self._volume(mp4)
        prompt = ("You are auditing a 16:9 animated Short for 'One Typo Away'. The image is a chronological contact sheet with timestamps. "
                  "Transcript: %s\nFrame metrics: %s\nEvaluate: frame 0 shock and full-bleed composition (no black bars/border), hook alignment 00:00-00:03, "
                  "yellow bold lower-third captions (2-4 words, no collision with faces), consistent stylized 2.5D/3D look without garbled text or corrupted textures. "
                  "Give composite_score 0-100 and repair_directives if below 80." %
                  (" ".join(s.text for s in script.segments)[:1800], json.dumps({k: frame_audit[k] for k in ("frame_0_ok", "full_frame_ok", "caption_visibility_ratio", "issues")})))
        try:
            res = self.llm.analyze_contact_sheet_vision(base64.b64encode(sheet_path.read_bytes()).decode(), prompt, WatchAndReaAuditResult)
            res.audio_mix_ok = -22.0 <= vol["mean"] <= -8.0
            return res, "groq_vision_llama4", vol  # type: ignore[return-value]
        except Exception as ex:
            log.error("WATCH_ENGINE_FAILURE: %s", str(ex)[:200])
            ok = frame_audit["passed"]
            res = WatchAndReaAuditResult(
                frame_0_poster_ok=frame_audit["frame_0_ok"], hook_aligned=True, captions_ok=frame_audit["caption_visibility_ratio"] >= 0.55,
                audio_mix_ok=-22.0 <= vol["mean"] <= -8.0, full_bleed_3d_ok=frame_audit["full_frame_ok"],
                composite_score=88 if ok else 62, findings=[WatchFinding(category="engine", observation="vision model unavailable; local audit used", severity="warning")],
                repair_directives=[] if ok else list(frame_audit["issues"]))
            return res, "local_deterministic_frame_audit", vol


# ----------------------------------------------------------------------------
# rea-video: 6-pillar quality gate
# ----------------------------------------------------------------------------
class ReaVideoQualityGate:
    def evaluate(self, mp4: Path, script: EpisodeScriptPackage, plan: ShotDirectorPlan, watch: WatchAndReaAuditResult,
                 frame_audit: Dict[str, Any], vol: Dict[str, float], anchored_sfx: int, caption_chunks: List[List[Dict[str, Any]]]) -> Dict[str, Any]:
        hard: List[str] = []
        info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)]).stdout)
        v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
        a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
        dur = float(info["format"].get("duration", 0))
        if not v:
            hard.append("missing_video")
        elif (v["codec_name"], v["width"], v["height"], v.get("pix_fmt")) != ("h264", 1920, 1080, "yuv420p") or v.get("r_frame_rate") != "30/1":
            hard.append("wrong_video_format")
        if not a:
            hard.append("missing_audio")
        elif a["codec_name"] != "aac" or int(a["sample_rate"]) != 48000 or a["channels"] != 2:
            hard.append("wrong_audio_format")
        if not 60.0 <= dur <= 115.0:
            hard.append("duration_%.1fs" % dur)
        for k, bad in (("frame0_dark", not frame_audit["frame_0_ok"]), ("black_frames", frame_audit["black_frame_count"] > 0),
                       ("frozen_runs", frame_audit["frozen_run_count"] > 0), ("border", not frame_audit["full_frame_ok"])):
            if bad:
                hard.append(k)
        longest = max((s.end_sec - s.start_sec for s in plan.shots), default=0)
        p1 = 100.0 if longest <= 4.5 and v else 40.0
        pix = 100.0 if frame_audit["passed"] else 0.0
        beats_ok = all(any(s.beat_role == b for s in script.segments) for b in BEATS)
        non_narr = sum(1 for s in script.segments if s.speaker != "NARRATOR")
        narr = 100.0 if beats_ok and non_narr >= 2 else 50.0 if beats_ok else 20.0
        max_w = max((len(c) for c in caption_chunks), default=0)
        sub = 100.0 if len(caption_chunks) >= 25 and max_w <= 4 and frame_audit["caption_visibility_ratio"] >= 0.55 else 45.0
        sfx_ratio = anchored_sfx / max(1, len(plan.shots))
        aud = 100.0 if a and vol["mean"] > -40 and sfx_ratio >= 0.55 else 40.0

        def avg(roles: Tuple[str, ...]) -> float:
            d = [s.end_sec - s.start_sec for s in plan.shots if s.beat_role in roles]
            return sum(d) / len(d) if d else 0.0
        rhythm = 100.0 if avg(("escalation", "climax_reversal")) <= avg(("context", "twist_setup")) else 40.0
        vision = float(watch.composite_score) if p1 >= 100 else min(float(watch.composite_score), 60.0)
        composite = 0.40 * vision + 0.20 * pix + 0.12 * narr + 0.10 * sub + 0.10 * aud + 0.08 * rhythm
        return dict(composite=round(composite, 1), hard_fail=hard, passed=composite >= 80 and not hard, duration=dur,
                    pillars=dict(visual=p1, pixel=pix, narrative=narr, subtitles=sub, audio=aud, rhythm=rhythm, vision=vision),
                    sfx_ratio=round(sfx_ratio, 2), repair_directives=list(watch.repair_directives))



# ----------------------------------------------------------------------------
# SEO package builder
# ----------------------------------------------------------------------------
EVERGREEN_TAGS = ["million dollar mistakes", "corporate loopholes", "finance stories", "business blunders", "wall street mistakes",
                  "3d animated stories", "true money stories", "engineering failures", "legal loopholes", "one typo away",
                  "fine print", "money mistakes", "business history", "costly errors", "shorts finance", "loophole explained",
                  "how companies lost millions", "financial blunders", "contract traps", "real money stories"]


class SeoPackageBuilder:
    def __init__(self, llm: GroqLLMClient):
        self.llm = llm

    def generate_seo_block(self, script: EpisodeScriptPackage) -> SeoVideoBlock:
        prompt = (
            "Create the YouTube SEO package for this Short by 'One Typo Away'.\nScript: %s\n"
            "primary_title: 5-8 words, strictly under 52 chars, ends with ONE emoji from 😱 🤔 😨 😮, never contains #shorts. ab_titles: 3 variants (paradox, dollar-stakes, loophole reveal). "
            "description_hook: 2 punchy sentences that do NOT spoil the twist. historical_context_note: 1 factual sentence. engagement_cta: 1 debate question. "
            "hashtags: 5-7 incl #finance #business #money #loopholes #mistakes plus 2 episode-specific. tags_csv: 25-35 comma-separated tags, 420-495 characters total. "
            "pinned_comment: one polarizing question." % " ".join(s.text for s in script.segments)
        )
        try:
            seo: SeoVideoBlock = self.llm.generate_structured_json(prompt, SeoVideoBlock, temperature=0.7)  # type: ignore[assignment]
        except Exception as ex:
            log.warning("SEO LLM failed: %s", str(ex)[:80])
            seo = SeoVideoBlock(primary_title=script.title, ab_titles=[script.title] * 3, description_hook=script.historical_context,
                                historical_context_note=script.historical_context, engagement_cta="Genius or reckless?",
                                hashtags=["#finance", "#business", "#money", "#loopholes", "#mistakes"], tags_csv="", pinned_comment="Would you have spotted it?")
        return self._fix(seo)

    @staticmethod
    def _fix(seo: SeoVideoBlock) -> SeoVideoBlock:
        emojis = "😱🤔😨😮"
        t = re.sub(r"#shorts", "", seo.primary_title, flags=re.I)
        t = "".join(ch for ch in t if ch not in emojis).strip()
        words = t.split()
        while words and len(" ".join(words)) + 2 >= 52:
            words.pop()
        seo.primary_title = " ".join(words) + " " + secrets.SystemRandom().choice(list(emojis))
        seo.ab_titles = [re.sub(r"#shorts", "", x, flags=re.I).strip() for x in seo.ab_titles][:3]
        while len(seo.ab_titles) < 3:
            seo.ab_titles.append(seo.primary_title)
        tags = [x.strip() for x in seo.tags_csv.split(",") if x.strip()]
        for e in EVERGREEN_TAGS:
            if e not in tags:
                tags.append(e)
        out: List[str] = []
        for tg in tags:
            if len(", ".join(out + [tg])) <= 495 and len(out) < 35:
                out.append(tg)
        seo.tags_csv = ", ".join(out)
        hs = [h if h.startswith("#") else "#" + h.replace(" ", "") for h in seo.hashtags][:7]
        for h in ("#finance", "#business", "#money", "#loopholes", "#mistakes"):
            if len(hs) < 5 and h not in hs:
                hs.append(h)
        seo.hashtags = hs
        return seo

    @staticmethod
    def write_individual_seo_file(ep: Dict[str, Any], seo_path: Path) -> None:
        s: SeoVideoBlock = ep["seo"]
        q: Dict[str, Any] = ep["qa"]
        fa = q["frame"]
        lines = [
            "TITLE", s.primary_title, "", "A/B TEST TITLE VARIANTS",
            *["%d. %s" % (i + 1, t) for i, t in enumerate(s.ab_titles)], "", "DESCRIPTION", s.description_hook, s.historical_context_note,
            s.engagement_cta, " ".join(s.hashtags), "", "TAGS", s.tags_csv, "", "HASHTAGS", " ".join(s.hashtags), "", "PINNED COMMENT", s.pinned_comment, "",
            "PRODUCTION & FRAME-BY-FRAME QA TELEMETRY",
            "File: %s" % ep["video_name"], "Duration: %.1fs" % q["duration"], "Shots: %d" % ep["shots"], "BPM: %d" % ep["bpm"],
            "Palette: %s" % ep["palette"], "Sub-pillar: %s" % ep["pillar"], "LLM model: %s" % ep["model"],
            "Frames decoded and verified: %d" % fa["total_frames_checked"], "Black frames: %d" % fa["black_frame_count"],
            "Frozen runs: %d" % fa["frozen_run_count"], "Full-frame edge ratio: %.3f" % fa["full_frame_edge_ratio"],
            "Watch engine: %s" % q["watch_engine"], "rea-video QA score: %.1f/100" % q["composite"], "",
        ]
        seo_path.write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def write_release_summary(eps: List[Dict[str, Any]], path: Path) -> None:
        out = ["# One Typo Away - %s" % datetime.datetime.utcnow().strftime("%Y-%m-%d"), ""]
        for i, ep in enumerate(eps, 1):
            out += ["## Episode %d" % i, "- Title: %s" % ep["title"], "- Subject: %s" % ep["subject"], "- Company: %s" % ep["subject"],
                    "- Slug: %s" % ep["slug"], "- Context: %s" % ep["context"], "- QA score: %.1f" % ep["qa"]["composite"], ""]
        path.write_text("\n".join(out), encoding="utf-8")


# ----------------------------------------------------------------------------
# Orchestrator
# ----------------------------------------------------------------------------
class ShortsFactoryOrchestrator:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.cf = CloudflareWorkersAIClient(cfg)
        self.llm = GroqLLMClient(cfg, self.cf)
        self.engine = NicheStoryEngine(self.llm)
        self.planner = ShotDirectorPlanner(self.llm)
        self.stage = ThreeJSStageBuilder()
        self.harness = PlaywrightRenderHarness()
        self.audio = AudioAndMasteringEngine()
        self.inspector = FrameByFrameVideoInspector()
        self.watcher = VideoWatchAuditor(self.llm)
        self.rea = ReaVideoQualityGate()
        self.seo = SeoPackageBuilder(self.llm)

    def run(self) -> None:
        self.cfg.validate()
        self.cfg.output_dir.mkdir(parents=True, exist_ok=True)
        prior = GitHubHistoryClient(self.cfg).fetch_previous_release_topics()
        seeds = self.engine.roll_random_topic_seeds(self.cfg.count)
        exclusion = list(prior)
        episodes: List[Dict[str, Any]] = []
        for i in range(self.cfg.count):
            with tempfile.TemporaryDirectory(prefix="ep%d_" % (i + 1)) as td:
                ep = self._run_episode(i + 1, seeds[i], exclusion, Path(td), self.cfg.custom_topics[i] if i < len(self.cfg.custom_topics) else "")
            exclusion += [ep["title"], ep["subject"], ep["slug"], ep["protagonist"]]
            episodes.append(ep)
            self.seo.write_individual_seo_file(ep, self.cfg.output_dir / ("seo%d.txt" % (i + 1)))
        self.seo.write_release_summary(episodes, self.cfg.output_dir / "release_summary.md")
        log.info("done: %d episodes", len(episodes))

    def _make_plates(self, plan: ShotDirectorPlan, script: EpisodeScriptPackage, ws: Path, base_seed: int, boost0: bool) -> Dict[str, str]:
        pal = CURATED_COLOR_PALETTES[script.color_palette_id]
        files: Dict[str, str] = {}
        for idx, p in enumerate(plan.plates):
            fn = "%s.png" % p.plate_id
            prompt = p.prompt + (". " + p.mood_lighting if p.mood_lighting else "")
            if idx == 0 and boost0:
                prompt = "brightly lit high-key dramatic poster composition, strong key lighting, " + prompt
            used = self.cf.generate_image(prompt, (base_seed + p.seed_offset) % (2 ** 31), ws / fn, pal, self.cfg.cf_image_model)
            log.info("plate %s via %s", p.plate_id, used)
            files[p.plate_id] = fn
        return files

    def _run_episode(self, n: int, seed: Dict[str, str], prior: List[str], ws: Path, custom: str) -> Dict[str, Any]:
        log.info("=== Episode %d seed %s ===", n, {k: v for k, v in seed.items() if k != "nonce"})
        cand = self.engine.select_original_topic(seed, prior, custom)
        script = self.engine.write_script(cand)
        log.info("script: %s (%d words)", script.title, NicheStoryEngine._wc(script))
        wavs = []
        for seg in script.segments:
            wp = ws / ("seg_%03d.wav" % seg.index)
            self.cf.synthesize_speech(seg.text, seg.speaker, wp)
            wavs.append(wp)
        voice = ws / "voice_master.wav"
        timed, amp = self.audio.assemble_voice_timeline(wavs, script.segments, voice)
        words = self.cf.align_words(voice, timed)
        plan = self.planner.build_shot_plan(script, timed, ffprobe_duration(voice))
        total = plan.screen_time_sec
        ysee = next((t["start"] for t in timed if t["text"].lower().startswith("you see")), total * 0.7)
        base_seed = secrets.randbelow(2 ** 30)
        boost0, safe, tight = False, False, False
        qa: Dict[str, Any] = {}
        plates: Dict[str, str] = {}
        final = ws / "final.mp4"
        for attempt in range(2):
            plates = self._make_plates(plan, script, ws, base_seed, boost0) if attempt == 0 or boost0 else plates
            raw = ws / "raw_render.mp4"
            sheet = ws / "storyboard_contact_sheet.jpg"
            for mode in ([safe] if safe else [False, True]):
                self.stage.build_stage_html(ws, plan, script.color_palette_id, plates, amp, safe_mode=mode)
                try:
                    self.harness.render_video_stream(ws, total, raw, sheet)
                    safe = mode
                    break
                except Exception as ex:
                    log.error("render failed (safe_mode=%s): %s", mode, str(ex)[:300])
                    if mode:
                        raise
            bgm, sfx, ass = ws / "bgm_master.wav", ws / "sfx_timeline.wav", ws / "captions.ass"
            self.audio.synthesize_bgm(total, plan.bpm, bgm, ysee)
            anchored = self.audio.synthesize_sfx_timeline(plan, sfx, total)
            chunks = self.audio.generate_ass_subtitles(words, ass, max_words=3 if tight else 4, margin_lr=180 if tight else 140)
            self.audio.master_final_mp4(raw, voice, bgm, sfx, ass, final, total)
            raw.unlink(missing_ok=True)
            if self.cfg.skip_qa:
                frame = dict(total_frames_checked=0, frame_0_ok=True, black_frame_count=0, frozen_run_count=0, full_frame_edge_ratio=1.0,
                             full_frame_ok=True, caption_visibility_ratio=1.0, passed=True, issues=[])
                watch, engine, vol = WatchAndReaAuditResult(), "skipped", {"mean": -14.0, "max": -1.0}
            else:
                frame = self.inspector.inspect_every_frame(final)
                watch, engine, vol = self.watcher.watch_and_audit(final, script, frame, ws)
            rea = self.rea.evaluate(final, script, plan, watch, frame, vol, anchored, chunks)
            log.info("QA attempt %d: score %.1f hard_fail=%s", attempt + 1, rea["composite"], rea["hard_fail"])
            qa = dict(frame=frame, watch_engine=engine, composite=rea["composite"], duration=rea["duration"])
            if rea["passed"] or attempt == 1:
                break
            boost0 = "frame0_dark" in rea["hard_fail"] or not frame["frame_0_ok"]
            safe = safe or any(k in rea["hard_fail"] for k in ("black_frames", "frozen_runs"))
            tight = frame["caption_visibility_ratio"] < 0.55 or not watch.captions_ok
        name = "video%d.mp4" % n
        shutil.copyfile(final, self.cfg.output_dir / name)
        seo = self.seo.generate_seo_block(script)
        return dict(title=script.title, subject=cand.company_or_subject, slug=script.slug, context=script.historical_context,
                    protagonist=seed["protagonist"], seo=seo, qa=qa, video_name=name, shots=len(plan.shots), bpm=plan.bpm,
                    palette=script.color_palette_id, pillar=script.pillar, model=self.llm.last_model or "unknown")


def main() -> int:
    ap = argparse.ArgumentParser(description="One Typo Away daily 3D Shorts factory")
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--output-dir", default="./dist")
    ap.add_argument("--skip-qa", action="store_true")
    args = ap.parse_args()
    cfg = Config.from_env(args)
    try:
        ShortsFactoryOrchestrator(cfg).run()
    except EnvironmentError as ex:
        log.error("%s", ex)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
