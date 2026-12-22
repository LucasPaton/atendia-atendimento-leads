"""Gera conversas SINTÉTICAS para popular o painel. Nenhum dado é de cliente real.

Uso: python -m atendimento.simular [--conversas 60] [--semente 42]
As conversas ficam marcadas como simuladas e espalhadas pelos últimos 14 dias.
"""

import argparse
import random

from atendimento import db
from atendimento.conversa import criar_conversa, processar_mensagem

NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Felipe", "Gabi", "Hugo", "Iara", "João"]

# Roteiros de conversa: cada um é uma lista de mensagens do cliente.
ROTEIROS = [
    ["Vocês têm SSD NVMe de 1 TB?", "Dá para parcelar no cartão?"],
    [
        "Procuro um notebook com i5 e 16 GB para trabalho",
        "Meu orçamento é até R$ 4.000",
        "Quero comprar hoje, meu nome é {nome} e meu telefone é (11) 9{tel}",
    ],
    ["Tem monitor de 24 polegadas?", "Qual o prazo de entrega para o Sul?"],
    [
        "Preciso de um roteador Wi-Fi 6, a internet aqui em casa não chega no quarto",
        "Quanto fica o kit mesh?",
        "Vou levar o mesh, pode mandar o link. {email}",
    ],
    ["Comprei pelo site e me arrependi, posso devolver?"],
    ["Meu produto veio com defeito, como aciono a garantia?", "Quero falar com um atendente"],
    ["Fui cobrado duas vezes no cartão, isso é um absurdo, vou no Procon"],
    ["Tem desconto pagando no Pix?", "Quanto custa o teclado mecânico?"],
    ["Vocês consertam geladeira?"],
    ["Estou só olhando, tem webcam Full HD?"],
    [
        "Quero montar um home office, tenho uns 5 mil",
        "Preciso de notebook e monitor, é urgente",
        "Me chamo {nome}, meu e-mail é {email}",
    ],
    ["A partir de quanto o frete é grátis?", "Posso retirar na loja física?"],
    ["Tem headset gamer com microfone?", "Qual a garantia dele?"],
    ["Como vocês usam meus dados pessoais?"],
]


def simular(conversas: int, semente: int) -> int:
    aleatorio = random.Random(semente)
    db.criar_tabelas()
    for _ in range(conversas):
        nome = aleatorio.choice(NOMES)
        valores = {
            "nome": nome,
            "tel": f"{aleatorio.randint(1000, 9999)}-{aleatorio.randint(1000, 9999)}",
            "email": f"{nome.lower()}.{aleatorio.randint(10, 99)}@cliente.test",
        }
        conversa = criar_conversa(simulada=True)
        for mensagem in aleatorio.choice(ROTEIROS):
            processar_mensagem(conversa["id"], mensagem.format(**valores))
        # Espalha a conversa nos últimos 14 dias para o painel ter histórico.
        minutos = aleatorio.randint(0, 14 * 24 * 60)
        with db.conectar() as con:
            con.execute(
                "UPDATE conversas SET criada_em = criada_em - make_interval(mins => %s) "
                "WHERE id = %s",
                (minutos, conversa["id"]),
            )
            con.execute(
                "UPDATE mensagens SET criada_em = criada_em - make_interval(mins => %s) "
                "WHERE conversa_id = %s",
                (minutos, conversa["id"]),
            )
    return conversas


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--conversas", type=int, default=60)
    parser.add_argument("--semente", type=int, default=42)
    args = parser.parse_args()
    total = simular(args.conversas, args.semente)
    print(f"{total} conversas sintéticas criadas (marcadas como simuladas).")
