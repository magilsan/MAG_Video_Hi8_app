"""El manual de uso (README.md): para la pestaña «📖 Ayuda» y como página web suelta.

Uso para crear la página web:  uv run python hi8_manual.py "Manual.html"
"""
import html
import re
import sys
from pathlib import Path

README = Path(__file__).parent / "README.md"


def manual_text() -> str:
    return README.read_text(encoding="utf-8") if README.exists() else "_Manual no disponible._"


def slug(title: str) -> str:
    """Identificador de un título para los enlaces del índice, como hace GitHub:
    '3. Primeros pasos: tu primera cinta' -> '3-primeros-pasos-tu-primera-cinta'."""
    return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


def sections(text: str | None = None) -> tuple[str, list[tuple[str, str]]]:
    """Para la pestaña «📖 Ayuda»: (introducción, [(título, contenido) de cada sección '## ']).
    Se omite el índice y los enlaces internos (#...) pasan a negrita, porque Gradio pone
    a los títulos identificadores distintos de los de GitHub y esos enlaces no funcionarían."""
    text = manual_text() if text is None else text
    text = re.sub(r"\[([^\]]+)\]\(#[^)]+\)", r"**\1**", text)
    parts = re.split(r"^## ", text, flags=re.M)
    intro = parts[0].strip().removesuffix("---").strip()
    secciones = []
    for part in parts[1:]:
        title, _, body = part.partition("\n")
        if title.strip() != "Índice":
            secciones.append((title.strip(), body.strip().removesuffix("---").strip()))
    return intro, secciones


CSS = """
:root { color-scheme: light dark; --bg:#fff; --fg:#1f2328; --muted:#59636e; --line:#d1d9e0;
        --code:#f6f8fa; --accent:#e8590c; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#0d1117; --fg:#e6edf3; --muted:#9198a1; --line:#3d444d; --code:#161b22; }
}
body { background:var(--bg); color:var(--fg); margin:0;
       font:16px/1.6 -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; }
main { max-width: 900px; margin: 0 auto; padding: 32px 20px 80px; }
h1 { border-bottom: 3px solid var(--accent); padding-bottom: .3em; }
h2 { border-bottom: 1px solid var(--line); padding-bottom: .3em; margin-top: 2em; }
a { color: var(--accent); }
code { background: var(--code); padding: .15em .35em; border-radius: 6px; font-size: .9em; }
pre { background: var(--code); padding: 14px; border-radius: 8px; overflow-x: auto; }
pre code { padding: 0; }
.tabla { overflow-x: auto; }
table { border-collapse: collapse; margin: 1em 0; }
th, td { border: 1px solid var(--line); padding: 6px 12px; text-align: left; vertical-align: top; }
th { background: var(--code); }
blockquote { margin: 1em 0; padding: .5em 1em; border-left: 4px solid var(--accent);
             background: var(--code); border-radius: 0 8px 8px 0; }
hr { border: 0; border-top: 1px solid var(--line); margin: 2em 0; }
"""


def to_html(markdown_text: str) -> str:
    """Convierte el manual a una página web completa, con estilo y enlaces del índice."""
    from markdown_it import MarkdownIt  # solo hace falta al empaquetar (dependencia de desarrollo)

    md = MarkdownIt("commonmark").enable("table")
    tokens = md.parse(markdown_text)
    for i, tok in enumerate(tokens):           # dar a cada título su id para el índice
        if tok.type == "heading_open":
            tok.attrSet("id", slug(tokens[i + 1].content))
    body = md.renderer.render(tokens, md.options, {})
    body = body.replace("<table>", '<div class="tabla"><table>').replace("</table>", "</table></div>")
    title = html.escape(markdown_text.splitlines()[0].lstrip("# ").strip())
    return (f'<!doctype html>\n<html lang="es"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{title}</title><style>{CSS}</style></head>"
            f"<body><main>\n{body}</main></body></html>\n")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(to_html(manual_text()), encoding="utf-8")
