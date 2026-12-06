"""
AppleGuard AI — Theme System
Stage 2: Advanced theme manager with clean Dark Blue, Navy Blue, and Black themes
"""

from __future__ import annotations

import streamlit as st

from app.styles import get_complete_styles
from src.config import AVAILABLE_THEMES, DEFAULT_THEME, ENABLE_THEME_SWITCHING

# =============================================================================
# THEME DEFINITIONS
# =============================================================================

THEMES: dict[str, dict[str, str]] = {
    "Deep Blue": {
        "name": "Deep Blue",
        "mode": "dark",
        "primary": "#60A5FA",
        "secondary": "#182744",
        "background": "#0B1324",
        "surface": "#111C33",
        "text": "#F1F5F9",
        "muted_text": "#94A3B8",
        "accent": "#3B82F6",
        "border": "#223456",
        "button_bg": "#2563EB",
        "button_text": "#FFFFFF",
        "hero_start": "#0F1E3D",
        "hero_end": "#1E3A8A",
        "fresh_bg": "rgba(16, 185, 129, 0.14)",
        "fresh_border": "#34D399",
        "fresh_text": "#A7F3D0",
        "formalin_bg": "rgba(239, 68, 68, 0.14)",
        "formalin_border": "#F87171",
        "formalin_text": "#FECACA",
        "badge_high_bg": "rgba(16, 185, 129, 0.18)",
        "badge_high_text": "#6EE7B7",
        "badge_medium_bg": "rgba(245, 158, 11, 0.18)",
        "badge_medium_text": "#FCD34D",
        "badge_low_bg": "rgba(239, 68, 68, 0.18)",
        "badge_low_text": "#FCA5A5",
        "status_ready_bg": "rgba(16, 185, 129, 0.16)",
        "status_ready_text": "#6EE7B7",
        "status_processing_bg": "rgba(59, 130, 246, 0.18)",
        "status_processing_text": "#93C5FD",
        "status_warning_bg": "rgba(245, 158, 11, 0.18)",
        "status_warning_text": "#FCD34D",
        "code_bg": "#182744",
    },
    "Navy Blue": {
        "name": "Navy Blue",
        "mode": "dark",
        "primary": "#7DD3FC",
        "secondary": "#132B4D",
        "background": "#071426",
        "surface": "#0C1E38",
        "text": "#F0F9FF",
        "muted_text": "#93C5FD",
        "accent": "#0284C7",
        "border": "#1D3B66",
        "button_bg": "#0369A1",
        "button_text": "#FFFFFF",
        "hero_start": "#091A32",
        "hero_end": "#0C4A6E",
        "fresh_bg": "rgba(16, 185, 129, 0.14)",
        "fresh_border": "#34D399",
        "fresh_text": "#A7F3D0",
        "formalin_bg": "rgba(239, 68, 68, 0.14)",
        "formalin_border": "#F87171",
        "formalin_text": "#FECACA",
        "badge_high_bg": "rgba(16, 185, 129, 0.18)",
        "badge_high_text": "#6EE7B7",
        "badge_medium_bg": "rgba(245, 158, 11, 0.18)",
        "badge_medium_text": "#FCD34D",
        "badge_low_bg": "rgba(239, 68, 68, 0.18)",
        "badge_low_text": "#FCA5A5",
        "status_ready_bg": "rgba(16, 185, 129, 0.16)",
        "status_ready_text": "#6EE7B7",
        "status_processing_bg": "rgba(14, 165, 233, 0.18)",
        "status_processing_text": "#7DD3FC",
        "status_warning_bg": "rgba(245, 158, 11, 0.18)",
        "status_warning_text": "#FCD34D",
        "code_bg": "#132B4D",
    },
    "Midnight Black": {
        "name": "Midnight Black",
        "mode": "dark",
        "primary": "#93C5FD",
        "secondary": "#161B22",
        "background": "#050608",
        "surface": "#0D1015",
        "text": "#F8FAFC",
        "muted_text": "#9CA3AF",
        "accent": "#3B82F6",
        "border": "#262C36",
        "button_bg": "#1D4ED8",
        "button_text": "#FFFFFF",
        "hero_start": "#0B0E14",
        "hero_end": "#172554",
        "fresh_bg": "rgba(16, 185, 129, 0.14)",
        "fresh_border": "#34D399",
        "fresh_text": "#A7F3D0",
        "formalin_bg": "rgba(239, 68, 68, 0.14)",
        "formalin_border": "#F87171",
        "formalin_text": "#FECACA",
        "badge_high_bg": "rgba(16, 185, 129, 0.18)",
        "badge_high_text": "#6EE7B7",
        "badge_medium_bg": "rgba(245, 158, 11, 0.18)",
        "badge_medium_text": "#FCD34D",
        "badge_low_bg": "rgba(239, 68, 68, 0.18)",
        "badge_low_text": "#FCA5A5",
        "status_ready_bg": "rgba(16, 185, 129, 0.16)",
        "status_ready_text": "#6EE7B7",
        "status_processing_bg": "rgba(59, 130, 246, 0.18)",
        "status_processing_text": "#93C5FD",
        "status_warning_bg": "rgba(245, 158, 11, 0.18)",
        "status_warning_text": "#FCD34D",
        "code_bg": "#161B22",
    },
}


# =============================================================================
# THEME UTILITIES
# =============================================================================

def get_theme(theme_name: str = DEFAULT_THEME) -> dict[str, str]:
    """Return a theme dictionary, falling back safely if unknown."""

    if theme_name in THEMES:
        return THEMES[theme_name]
    if DEFAULT_THEME in THEMES:
        return THEMES[DEFAULT_THEME]
    return next(iter(THEMES.values()))


def get_available_themes() -> list[str]:
    """Return all configured theme names available in the registry."""

    configured = [name for name in AVAILABLE_THEMES if name in THEMES]
    return configured or list(THEMES.keys())


# =============================================================================
# CSS GENERATOR
# =============================================================================

def generate_theme_css(theme: dict[str, str]) -> str:
    """Generate complete CSS for the selected theme."""

    return get_complete_styles(theme)


# =============================================================================
# THEME SELECTOR
# =============================================================================

def theme_selector() -> str:
    """Render the sidebar theme selector and return the active theme name."""

    available = get_available_themes()
    fallback = DEFAULT_THEME if DEFAULT_THEME in available else available[0]

    current = st.session_state.get("appleguard_theme", fallback)
    if current not in available:
        current = fallback
    st.session_state.appleguard_theme = current

    if ENABLE_THEME_SWITCHING and len(available) > 1:
        selected = st.sidebar.selectbox(
            "🎨 Theme",
            available,
            key="appleguard_theme",
        )
        return str(selected)

    return current


# =============================================================================
# APPLY THEME
# =============================================================================

def apply_theme(theme_name: str = DEFAULT_THEME) -> dict[str, str]:
    """Apply the selected theme to Streamlit."""

    theme = get_theme(theme_name)
    st.markdown(generate_theme_css(theme), unsafe_allow_html=True)
    return theme


# =============================================================================
# QUICK PREVIEW CARD
# =============================================================================

def render_theme_preview(theme_name: str) -> None:
    """Render a small preview card for the selected theme."""

    theme = get_theme(theme_name)

    st.sidebar.markdown(
        f"""
        <div style="
            background:{theme['surface']};
            border:1px solid {theme['border']};
            border-radius:10px;
            padding:0.65rem 0.75rem;
            margin-top:0.5rem;
        ">
            <div style="color:{theme['primary']}; font-weight:700; font-size:0.9rem;">
                {theme.get('name', theme_name)}
            </div>
            <div style="margin-top:0.45rem;">
                <span style="
                    display:inline-block;
                    width:16px;
                    height:16px;
                    border-radius:50%;
                    background:{theme['button_bg']};
                    margin-right:6px;
                "></span>
                <span style="
                    display:inline-block;
                    width:16px;
                    height:16px;
                    border-radius:50%;
                    background:{theme['accent']};
                    margin-right:6px;
                "></span>
                <span style="
                    display:inline-block;
                    width:16px;
                    height:16px;
                    border-radius:50%;
                    background:{theme['background']};
                    border:1px solid {theme['border']};
                "></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# COMPLETE THEME INITIALIZER
# =============================================================================

def initialize_theme(render_controls: bool = True) -> dict[str, str]:
    """Apply the active theme and optionally render sidebar theme controls."""

    if render_controls:
        selected = theme_selector()
        render_theme_preview(selected)
        return apply_theme(selected)

    available = get_available_themes()
    fallback = DEFAULT_THEME if DEFAULT_THEME in available else available[0]
    selected = st.session_state.get("appleguard_theme", fallback)
    if selected not in available:
        selected = fallback
        st.session_state.appleguard_theme = selected
    return apply_theme(selected)


# =============================================================================
# PUBLIC EXPORTS
# =============================================================================

__all__ = [
    "DEFAULT_THEME",
    "THEMES",
    "apply_theme",
    "generate_theme_css",
    "get_available_themes",
    "get_theme",
    "initialize_theme",
    "render_theme_preview",
    "theme_selector",
]


# =============================================================================
# DEVELOPMENT TEST
# =============================================================================

if __name__ == "__main__":
    print("AppleGuard AI Theme System — Stage 2")
    print("-" * 50)

    for name in get_available_themes():
        theme = get_theme(name)
        print(f"{name:18} | {theme['primary']} | {theme['background']}")
