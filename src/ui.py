"""Institutional theme tokens and HTML component helpers for SQiL."""

FONT_CSS = "https://" + "https://googleapis.com"
SVG_NS = "http://" + "www.w3.org/2000/svg"

def get_theme(dark_mode: bool) -> dict:
    """Return institutional colour tokens for default alabaster light or obsidian dark mode."""
    if dark_mode:
        return {
            "bg": "#090D16", "card": "#111827", "card_alt": "#161F33",
            "border": "#1E293B", "ink": "#F8FAFC", "mute": "#94A3B8",
            "accent": "#38BDF8", "accent_soft": "rgba(56, 189, 248, 0.12)",
        }
    return {
        "bg": "#F8FAFC", "card": "#FFFFFF", "card_alt": "#F1F5F9",
        "border": "#E2E8F0", "ink": "#0F172A", "mute": "#475569",
        "accent": "#0284C7", "accent_soft": "rgba(2, 132, 199, 0.08)",
    }

def build_base_css(t: dict) -> str:
    """Build global CSS overriding default Streamlit chrome with clean typography and responsive cards."""
    return (
        f"<style>@import url('{FONT_CSS}');"
        "#MainMenu, header, footer { visibility: hidden; height: 0; }"
        f"html, body, .stApp {{ background-color: {t['bg']} !important; color: {t['ink']} !important; font-family: 'Plus Jakarta Sans', sans-serif !important; overflow-x: hidden !important; }}"
        ".block-container { max-width: 1080px !important; padding: 1.5rem 1.25rem 3.5rem !important; }"
        ".sqil-header { display: flex; align-items: center; gap: 14px; margin-bottom: 0.25rem; }"
        f".sqil-title {{ font-size: 1.65rem; font-weight: 800; letter-spacing: -0.03em; color: {t['ink']}; margin: 0; }}"
        f".sqil-pill {{ font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; font-weight: 500; padding: 4px 10px; border-radius: 999px; background: {t['accent_soft']}; color: {t['accent']}; border: 1px solid {t['border']}; }}"
        f".sqil-sub {{ color: {t['mute']}; font-size: 0.96rem; margin-bottom: 1.4rem; }}"
        ".kpi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 1rem 0 1.5rem; }"
        f".kpi-card {{ background: {t['card']}; border: 1px solid {t['border']}; border-radius: 14px; padding: 1.1rem 1.25rem; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); }}"
        f".kpi-label {{ font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: {t['mute']}; }}"
        f".kpi-val {{ font-family: 'JetBrains Mono', monospace; font-size: 1.55rem; font-weight: 700; color: {t['ink']}; margin-top: 6px; line-height: 1.2; }}"
        f".kpi-val-role {{ font-size: 1.18rem; font-weight: 700; color: {t['accent']}; margin-top: 8px; line-height: 1.25; }}"
        f".hero-box {{ background: {t['card']}; border: 1px solid {t['border']}; border-radius: 16px; padding: 1.35rem 1.5rem; margin: 1rem 0 1.4rem; }}"
        f".prog-track {{ width: 100%; height: 10px; background: {t['card_alt']}; border-radius: 999px; overflow: hidden; margin: 12px 0 8px; }}"
        f".prog-fill {{ height: 100%; background: {t['accent']}; border-radius: 999px; }}"
        f".stSelectbox label, .stMultiSelect label {{ font-weight: 600 !important; font-size: 0.84rem !important; color: {t['mute']} !important; }}"
        "@media (max-width: 720px) { .kpi-grid { grid-template-columns: 1fr; } }"
        "</style>"
    )

def render_header_html(last_updated: str, t: dict) -> str:
    """Return header markup with geometric L -> S SVG brand mark."""
    svg = (
        f"<svg width='34' height='34' viewBox='0 0 36 36' fill='none' xmlns='{SVG_NS}'>"
        f"<rect width='36' height='36' rx='9' fill='{t['accent']}'/>"
        "<path d='M11 10V23H18M25 13H19C17.9 13 17 13.9 17 15C17 16.1 17.9 17 19 17H23C24.1 17 25 17.9 25 19V22C25 23.1 24.1 24 23 24H17' stroke='white' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'/>"
        "</svg>"
    )
    return (
        f"<div class='sqil-header'>{svg}<h1 class='sqil-title'>SQiL</h1><span class='sqil-pill'>{last_updated}</span></div>"
        "<div class='sqil-sub'>Factual computer science role demand, skill weights, and exact posting coverage.</div>"
    )
