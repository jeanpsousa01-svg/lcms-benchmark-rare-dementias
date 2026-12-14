"""Auditoria do deposito antes de publicar no GitHub (plano 2026-12-14, Tarefa 3).

Uso:
    python Chemistry_Methods/scripts/cm_deposit_audit.py [PASTA]   (padrao: Chemistry_Methods/deposito)

Procura, em todo arquivo de texto da pasta:
  - segredos e dados pessoais: token de 32 caracteres hexadecimais (formato da chave Elsevier), tokens do
    GitHub, enderecos de e-mail e caminhos locais de perfil de usuario do Windows;
  - citacoes longas: trechos entre aspas com 15 palavras ou mais (possivel texto de terceiros), so em
    arquivos de dados e documentos (nao em codigo .py); em CSV, dentro de cada celula ja decodificada.
Imprime JSON com as duas listas e sai com codigo 1 se houver qualquer segredo; citacoes so sao relatadas.
"""
import csv
import json
import re
import sys
from pathlib import Path

TEXT_SUFFIXES = {".csv", ".md", ".txt", ".json", ".py", ".cff", ".yml", ".yaml", ".toml", ".cfg", ""}
QUOTE_RE = re.compile(r'"([^"\n]+)"|\u201c([^\u201d\n]+)\u201d|\u2018([^\u2019\n]+)\u2019'
                      r"|(?<!\w)'([^'\n]+)'(?!\w)")
SECRET_RES = (
    re.compile(r"(?<![0-9A-Fa-f])[0-9a-f]{32}(?![0-9A-Fa-f])"),
    re.compile(r"\b(?:gho|ghp|ghs|ghu)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b[A-Za-z]:[\\/]+Users\b"),
)


def long_quotes(text: str, min_words: int = 15) -> list:
    """Trechos entre aspas retas ou curvas com pelo menos `min_words` palavras."""
    out = []
    for m in QUOTE_RE.finditer(text):
        q = next(g for g in m.groups() if g)
        if len(q.split()) >= min_words:
            out.append(q)
    return out


def secrets_and_paths(text: str) -> list:
    """Possiveis segredos, e-mails e caminhos locais encontrados no texto."""
    return [m.group(0) for rx in SECRET_RES for m in rx.finditer(text)]


def audit(root: Path) -> dict:
    """{"quotes": [(arquivo, linha, trecho)], "secrets": [(arquivo, linha, achado)]} em arquivos de texto."""
    root = Path(root)
    res = {"quotes": [], "secrets": []}
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if not f.is_file() or rel.parts[0] == ".git" or f.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            lines = f.read_text(encoding="utf-8-sig").splitlines()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(lines, 1):
            res["secrets"] += [(rel.as_posix(), n, s) for s in secrets_and_paths(line)]
        if f.suffix.lower() == ".py":
            continue
        if f.suffix.lower() == ".csv":  # aspas de campo CSV nao sao citacao: le a celula decodificada
            reader = csv.reader(lines, delimiter=";")
            for row in reader:
                res["quotes"] += [(rel.as_posix(), reader.line_num, q) for cell in row for q in long_quotes(cell)]
        else:
            for n, line in enumerate(lines, 1):
                res["quotes"] += [(rel.as_posix(), n, q) for q in long_quotes(line)]
    return res


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(__file__).resolve().parents[1] / "deposito"
    res = audit(root)
    print(json.dumps({"pasta": str(root), "segredos": len(res["secrets"]), "citacoes_longas": len(res["quotes"]),
                      **res}, ensure_ascii=False, indent=1))
    return 1 if res["secrets"] else 0


if __name__ == "__main__":
    sys.exit(main())
