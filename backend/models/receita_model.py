"""Receitas médicas: registo, aprovação e regras de validade."""
import os
from datetime import date, datetime, timedelta, timezone

from .db import get_connection

# Prazo máximo depois da emissão. Confirmar o prazo legal com o farmacêutico.
VALIDADE_DIAS = int(os.getenv("RECEITA_VALIDADE_DIAS", "30"))


def hoje() -> date:
    return datetime.now(timezone(timedelta(hours=-1))).date()  # Cabo Verde


def calcular_validade(emissao: date, validade: date = None) -> date:
    if emissao > hoje():
        raise ValueError("A data de emissão não pode estar no futuro")
    limite = emissao + timedelta(days=VALIDADE_DIAS)
    validade = min(validade or limite, limite)
    if validade < emissao:
        raise ValueError("A validade não pode ser anterior à emissão")
    if validade < hoje():
        raise ValueError(f"Receita expirada em {validade:%d/%m/%Y}")
    return validade


def _itens(conn, receita_id):
    """Medicamentos prescritos e quanto já foi vendido (vendas anuladas não contam)."""
    rows = conn.execute(
        """SELECT ri.medicamento_id, m.nome, ri.quantidade,
                  COALESCE((SELECT SUM(vi.quantidade) FROM venda_itens vi
                            JOIN vendas v ON v.id = vi.venda_id
                            WHERE vi.receita_id = ri.receita_id AND v.anulada = 0
                              AND vi.medicamento_id = ri.medicamento_id), 0) AS vendido
           FROM receita_itens ri JOIN medicamentos m ON m.id = ri.medicamento_id
           WHERE ri.receita_id = %s ORDER BY m.nome""",
        (receita_id,),
    ).fetchall()
    return [dict(r, disponivel=r["quantidade"] - r["vendido"]) for r in rows]


def criar_receita(numero, paciente, medico, emissao, validade, itens: dict,
                  ficheiro_nome, ficheiro_caminho, carregado_por):
    conn = get_connection()
    try:
        repetida = conn.execute(
            """SELECT id FROM receitas_medicas WHERE lower(numero) = lower(%s)
               AND lower(medico_nome) = lower(%s) AND estado <> 'rejeitada'""",
            (numero, medico),
        ).fetchone()
        if repetida:
            raise ValueError("Esta receita já foi registada")
        for med_id in itens:
            if not conn.execute("SELECT id FROM medicamentos WHERE id = %s", (med_id,)).fetchone():
                raise ValueError(f"Medicamento #{med_id} não encontrado")
        receita_id = conn.execute(
            """INSERT INTO receitas_medicas (numero, paciente_nome, medico_nome, data_emissao,
                   data_validade, ficheiro_nome, ficheiro_caminho, carregado_por)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (numero, paciente, medico, emissao, validade, ficheiro_nome, ficheiro_caminho, carregado_por),
        ).fetchone()["id"]
        for med_id, qtd in itens.items():
            conn.execute(
                "INSERT INTO receita_itens (receita_id, medicamento_id, quantidade) VALUES (%s,%s,%s)",
                (receita_id, med_id, qtd),
            )
        conn.commit()
        return receita_id
    finally:
        conn.close()


def listar_receitas(estado: str = None):
    conn = get_connection()
    try:
        filtro, args = ("WHERE estado = %s", (estado,)) if estado else ("", ())
        rows = conn.execute(f"SELECT * FROM receitas_medicas {filtro} ORDER BY id DESC", args).fetchall()
        saida = []
        for r in rows:
            d = dict(r, itens=_itens(conn, r["id"]), expirada=r["data_validade"] < hoje())
            d.pop("ficheiro_caminho")
            saida.append(d)
        return saida
    finally:
        conn.close()


def obter_receita(receita_id: int):
    conn = get_connection()
    try:
        r = conn.execute("SELECT * FROM receitas_medicas WHERE id = %s", (receita_id,)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def decidir_receita(receita_id: int, estado: str, utilizador: str, motivo: str = None):
    """Aprova (só pendentes) ou rejeita (pendentes ou já aprovadas)."""
    conn = get_connection()
    try:
        r = conn.execute("SELECT * FROM receitas_medicas WHERE id = %s FOR UPDATE", (receita_id,)).fetchone()
        if not r:
            raise LookupError("Receita não encontrada")
        permitidos = ("pendente",) if estado == "aprovada" else ("pendente", "aprovada")
        if r["estado"] not in permitidos:
            raise ValueError(f"A receita já está {r['estado']}")
        if estado == "aprovada" and r["data_validade"] < hoje():
            raise ValueError("Não é possível aprovar uma receita expirada")
        conn.execute(
            """UPDATE receitas_medicas SET estado=%s, validado_por=%s, motivo_rejeicao=%s,
               validado_em=CURRENT_TIMESTAMP WHERE id=%s""",
            (estado, utilizador, motivo, receita_id),
        )
        conn.commit()
    finally:
        conn.close()


def validar_para_venda(conn, itens: list):
    """Chamada dentro da transação da venda. Preenche nº e médico a partir da receita."""
    pedidos = {}
    for item in itens:
        med = conn.execute(
            "SELECT nome, requer_receita FROM medicamentos WHERE id = %s", (item["medicamento_id"],)
        ).fetchone()
        if not med or not med["requer_receita"]:
            item["receita_id"] = item["receita_numero"] = item["receita_medico"] = None
            continue
        if not item.get("receita_id"):
            raise ValueError(f"'{med['nome']}' exige uma receita médica aprovada")
        chave = (item["receita_id"], item["medicamento_id"])
        pedidos[chave] = pedidos.get(chave, 0) + item["quantidade"]

    # FOR UPDATE: duas vendas ao mesmo tempo não podem gastar a mesma receita.
    for (receita_id, med_id), qtd in sorted(pedidos.items()):
        r = conn.execute("SELECT * FROM receitas_medicas WHERE id = %s FOR UPDATE", (receita_id,)).fetchone()
        if not r:
            raise ValueError("Receita não encontrada")
        if r["estado"] != "aprovada":
            raise ValueError(f"A receita {r['numero']} não está aprovada (estado: {r['estado']})")
        if r["data_validade"] < hoje():
            raise ValueError(f"A receita {r['numero']} está expirada")
        linha = next((i for i in _itens(conn, receita_id) if i["medicamento_id"] == med_id), None)
        if not linha:
            raise ValueError(f"Este medicamento não consta na receita {r['numero']}")
        if qtd > linha["disponivel"]:
            raise ValueError(
                f"A receita {r['numero']} só permite mais {linha['disponivel']} de '{linha['nome']}'")
        for item in itens:
            if item.get("receita_id") == receita_id:
                item["receita_numero"], item["receita_medico"] = r["numero"], r["medico_nome"]