"""Auditoria do deposito: segredos, e-mails, caminhos locais e citacoes longas (plano 2026-12-14, Tarefa 3)."""
from cm_data import CM
from cm_deposit_audit import audit, long_quotes, secrets_and_paths


def test_long_quotes_counts_words():
    assert long_quotes('a "one two three" b') == []
    words = " ".join(["w"] * 15)
    assert long_quotes(f'x "{words}" y') == [words]
    assert long_quotes(f"x \u201c{words}\u201d y") == [words]


def test_long_quotes_respects_min_words():
    words = " ".join(["w"] * 14)
    assert long_quotes(f'"{words}"') == []
    assert long_quotes(f'"{words}"', min_words=10) == [words]


def test_secrets_detects_key_email_and_path():
    key, mail, path = "0123456789abcdef" * 2, "a" + "@b.org", "C:" + "\\" + "Users" + "\\x"
    hits = secrets_and_paths(f"k={key} mail {mail} {path}")
    assert len(hits) == 3


def test_secrets_detects_github_tokens_and_forward_slash_path():
    hits = secrets_and_paths("t=" + "gho" + "_abcdefghijklmnopqrstuvwxyz0123456789 p=C:" + "/Users/x")
    assert len(hits) == 2


def test_secrets_ignores_dois_and_plain_text():
    assert secrets_and_paths("https://doi.org/10.1021/ac9014947 and 10.1186/s13024-023-00657-w") == []


def test_audit_reports_relative_path_and_line(tmp_path):
    (tmp_path / "sub").mkdir()
    mail = "x" + "@y.org"
    (tmp_path / "sub" / "a.csv").write_text(f"ok\nmail {mail}\n", encoding="utf-8")
    (tmp_path / "b.bin").write_bytes(mail.encode())
    res = audit(tmp_path)
    assert res["secrets"] == [("sub/a.csv", 2, mail)]


def test_audit_csv_field_quoting_is_not_a_quote(tmp_path):
    words = " ".join(["w"] * 20)
    (tmp_path / "a.csv").write_text(f'id;nota\nR1;"{words}; with a delimiter"\n', encoding="utf-8")
    assert audit(tmp_path)["quotes"] == []


def test_audit_csv_embedded_quote_is_reported(tmp_path):
    words = " ".join(["w"] * 15)
    (tmp_path / "a.csv").write_text(f'id;nota\nR1;"says ""{words}"" here"\n', encoding="utf-8")
    assert audit(tmp_path)["quotes"] == [("a.csv", 2, words)]


def test_audit_python_strings_are_not_quotes(tmp_path):
    words = " ".join(["w"] * 20)
    (tmp_path / "a.py").write_text(f'x = "{words}"\n', encoding="utf-8")
    assert audit(tmp_path)["quotes"] == []


def test_audit_real_deposit_has_no_secrets():
    assert audit(CM / "deposito")["secrets"] == []


def test_long_quotes_single_quotes_but_not_apostrophes():
    words = " ".join(["w"] * 15)
    assert long_quotes(f"x '{words}' y") == [words]
    assert long_quotes(f"x \u2018{words}\u2019 y") == [words]
    assert long_quotes("Alzheimer's disease and Parkinson's disease " + words) == []
