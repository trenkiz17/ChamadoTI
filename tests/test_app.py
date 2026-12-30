import io

from app import create_app, decorate

PASSWORD = "exemplo-local"


def post(client, url, **fields):
    with client.session_transaction() as session:
        fields["csrf"] = session["token"]
    return client.post(url, data=fields, follow_redirects=True)


def setup(tmp_path, demo=""):
    app = create_app(tmp_path)
    app.testing = True
    client = app.test_client()
    client.get("/entrar")
    assert (
        post(
            client, "/entrar", login="admin", password=PASSWORD, name="Admin", demo=demo
        ).status_code
        == 200
    )
    return app, client


def member(app, admin, login, role):
    assert (
        post(
            admin, "/equipe", login=login, name=login, role=role, password=PASSWORD
        ).status_code
        == 200
    )
    client = app.test_client()
    client.get("/entrar")
    assert post(client, "/entrar", login=login, password=PASSWORD).status_code == 200
    return client


def new(c, **extra):
    return post(
        c,
        "/novo",
        title="Tela com falha",
        body="Exemplo de relato",
        priority="Alta",
        category="Hardware",
        **extra,
    )


def test_workflow(tmp_path):
    app, admin = setup(tmp_path)
    user = member(app, admin, "ana", "Solicitante")
    tech = member(app, admin, "rui", "Técnico")
    assert new(user).status_code == 200
    path = "/chamados/1"
    fields = {
        "action": "manage",
        "version": 1,
        "agent": 3,
        "priority": "Alta",
        "status": "Resolvido",
    }
    assert post(tech, path, **fields).status_code == 400
    assert "Conferido" in post(tech, path, note="Conferido", **fields).text
    assert post(tech, path, note="Repetido", **fields).status_code == 409
    assert "4/5" in post(user, path, action="rate", score=4).text
    assert post(user, path, action="rate", score=2).status_code == 403
    assert (
        "Voltou a falhar"
        in post(user, path, action="reopen", version=2, reason="Voltou a falhar").text
    )


def test_access(tmp_path):
    app, admin = setup(tmp_path)
    a = member(app, admin, "ana", "Solicitante")
    b = member(app, admin, "bia", "Solicitante")
    new(a, file=(io.BytesIO(b"publico"), "teste.txt"))
    path = "/chamados/1"
    assert b.get(path).status_code == 404
    assert b.get("/anexos/1").status_code == 404
    assert a.get("/anexos/1").data == b"publico"
    assert a.get("/equipe").status_code == 403
    assert (
        post(a, path, action="reply", private=1, message="privado").status_code == 403
    )
    post(
        admin,
        path,
        action="reply",
        private=1,
        message="interno",
        file=(io.BytesIO(b"nota"), "nota.txt"),
    )
    assert "interno" not in a.get(path).text
    assert a.get("/anexos/2").status_code == 404
    assert admin.get("/anexos/2").data == b"nota"
    assert "Tela com falha" not in b.get("/exportar").text
    assert "Tela com falha" in a.get("/exportar").text


def test_demo(tmp_path):
    _, c = setup(tmp_path, "on")
    for route in (
        "/",
        "/equipamentos",
        "/conta",
        "/base",
        "/equipe",
        "/novo",
        "/quadro",
        "/fila",
        "/relatorios",
    ):
        assert c.get(route).status_code == 200
    assert "67%" in c.get("/").text
    assert len(c.get("/exportar?code=PR-008").text.splitlines()) == 3
    assert "recepção" in c.get("/fila?q=recepcao").text


def test_invalid_attachment_rolls_back(tmp_path):
    _, c = setup(tmp_path)
    assert new(c, file=(io.BytesIO(b"exemplo"), "foto.pdf")).status_code == 400
    assert "Tela com falha" not in c.get("/fila").text
    assert new(c, file=(io.BytesIO(b"x" * 1048577), "arquivo.txt")).status_code == 400


def test_sla():
    for end, late in [(14400, False), (14401, True)]:
        assert (
            decorate({"priority": "Crítica", "opened": 0, "closed": end})["late"]
            is late
        )


def test_session(tmp_path):
    _, c = setup(tmp_path)
    assert c.post("/novo").status_code == 400
    assert (
        post(c, "/conta", old=PASSWORD, password="outra-senha-local").status_code == 200
    )
    post(c, "/sair")
    assert c.get("/fila").status_code == 302
    assert "inválidos" in post(c, "/entrar", login="admin", password=PASSWORD).text
    assert (
        "Visão geral"
        in post(c, "/entrar", login="admin", password="outra-senha-local").text
    )
