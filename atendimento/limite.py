"""Limite de uso da demonstração pública: protege a cota grátis da chave do LLM.

Cada visitante pode fazer uma fatia da cota diária (padrão 5%) e o projeto inteiro para
num teto (padrão 80%), para sempre sobrar folga. Passou do limite, a Suindara segue no modo
demonstração, que não gasta nada. Só conta quando há LLM de verdade ligado.
"""

import os
import threading
from datetime import date


class Limite:
    def __init__(self, cota_diaria: int, pct_visitante: float, pct_teto: float):
        self.por_visitante = max(1, int(cota_diaria * pct_visitante / 100))
        self.teto = max(1, int(cota_diaria * pct_teto / 100))
        self._dia, self._total, self._visitantes = date.today(), 0, {}
        self._trava = threading.Lock()

    def registrar(self, visitante: str) -> str | None:
        """Conta uma pergunta. None = pode usar o LLM; 'visitante' ou 'geral' = estourou."""
        # ponytail: contadores em memória; zeram quando o serviço reinicia ou dorme (ok numa demo)
        with self._trava:
            if (hoje := date.today()) != self._dia:
                self._dia, self._total, self._visitantes = hoje, 0, {}
            if self._total >= self.teto:
                return "geral"
            if self._visitantes.get(visitante, 0) >= self.por_visitante:
                return "visitante"
            self._total += 1
            self._visitantes[visitante] = self._visitantes.get(visitante, 0) + 1
            return None


def do_ambiente() -> Limite:
    return Limite(
        int(os.environ.get("COTA_DIARIA", "200")),
        float(os.environ.get("LIMITE_SESSAO_PCT", "5")),
        float(os.environ.get("TETO_DIARIO_PCT", "80")),
    )


if __name__ == "__main__":
    lim = Limite(100, 5, 10)
    assert [lim.registrar("a") for _ in range(6)] == [None] * 5 + ["visitante"]
    assert [lim.registrar(str(i)) for i in range(6)] == [None] * 5 + ["geral"]
    print("ok")
