"""Normalização de texto usada pela busca, pelos guardrails e pelas regras de lead."""

import re
import unicodedata

STOPWORDS = set(
    "a o as os um uma uns umas de da do das dos em no na nos nas por para pra com sem e ou "
    "que se me mim meu minha voce voces vc eu ele ela nos eles elas isso isto esse essa este "
    "esta ai la qual quais quanto como onde quando ser ter tem tenho temos vou vai sou esta "
    "estou ao aos ja mais muito pode posso queria quero gostaria saber oi ola bom boa dia "
    "tarde noite obrigado obrigada favor por sim nao tudo bem".split()
)


def normalizar(texto: str) -> str:
    """Minúsculas e sem acento: 'Promoção' e 'promocao' viram a mesma coisa."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


def palavras(texto: str) -> list[str]:
    """Palavras relevantes (sem stopwords) do texto normalizado."""
    return [p for p in re.findall(r"[a-z0-9]+", normalizar(texto)) if p not in STOPWORDS]


def contem(texto_normalizado: str, termos: tuple[str, ...]) -> bool:
    return any(t in texto_normalizado for t in termos)
