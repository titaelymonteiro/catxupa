"""Testes do backup e restauro da base de dados (formato JSON / PostgreSQL)."""
import json


def test_backup_descarrega_json(client, admin_headers):
    resp = client.get("/backup", headers=admin_headers)
    assert resp.status_code == 200
    dados = json.loads(resp.content.decode("utf-8"))
    assert dados["sistema"] == "Farmácia CV"
    assert dados["motor"] == "postgresql"
    assert "usuarios" in dados["tabelas"]
    assert "medicamentos" in dados["tabelas"]
    assert "attachment" in resp.headers.get("content-disposition", "")


def test_restaurar_repoe_dados(client, admin_headers):
    # criar um marcador
    client.post(
        "/clientes",
        json={"nome": "MarcadorBackup", "telefone": "9", "email": "m@m.cv", "endereco": "A"},
        headers=admin_headers,
    )

    backup = client.get("/backup", headers=admin_headers).content

    # apagar o marcador
    cid = next(
        c["id"] for c in client.get("/clientes", headers=admin_headers).json()
        if c["nome"] == "MarcadorBackup"
    )
    client.delete(f"/clientes/{cid}", headers=admin_headers)
    assert not any(
        c["nome"] == "MarcadorBackup"
        for c in client.get("/clientes", headers=admin_headers).json()
    )

    # restaurar
    resp = client.post(
        "/restaurar",
        files={"ficheiro": ("bk.json", backup, "application/json")},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    assert any(
        c["nome"] == "MarcadorBackup"
        for c in client.get("/clientes", headers=admin_headers).json()
    )


def test_restaurar_ficheiro_invalido(client, admin_headers):
    resp = client.post(
        "/restaurar",
        files={"ficheiro": ("x.json", b"isto nao e uma base de dados", "application/json")},
        headers=admin_headers,
    )
    assert resp.status_code == 400


def test_backup_e_so_admin(client, funcionario_headers):
    assert client.get("/backup", headers=funcionario_headers).status_code == 403


def test_restaurar_e_so_admin(client, funcionario_headers):
    resp = client.post(
        "/restaurar",
        files={"ficheiro": ("x.json", b'{"tabelas":{}}', "application/json")},
        headers=funcionario_headers,
    )
    assert resp.status_code == 403
