"""Dados fictícios opcionais, inseridos somente na configuração inicial."""


def populate(conn, admin, now):
    for code, model, location in [
        ("NB-014", "Notebook 14″", "Financeiro"),
        ("PR-008", "Multifuncional", "Recepção"),
        ("AP-003", "Ponto de acesso", "Auditório"),
        ("PC-027", "Desktop", "Laboratório"),
    ]:
        conn.execute(
            "INSERT INTO assets(code,model,location) VALUES(?,?,?)",
            (code, model, location),
        )
    examples = [
        (
            "Monitor sem sinal",
            "Hardware",
            4,
            "Normal",
            58,
            "Resolvido",
            "O segundo monitor não exibe a imagem.",
            "Entrada de vídeo corrigida e validada.",
        ),
        (
            "Fila de impressão parada",
            "Impressão",
            2,
            "Alta",
            39,
            "Resolvido",
            "Os documentos ficam na fila.",
            "Impressora definida como padrão e página de teste impressa.",
        ),
        (
            "Exportação de planilha",
            "Software",
            1,
            "Baixa",
            36,
            "Resolvido",
            "Preciso de uma cópia em CSV.",
            "Arquivo exportado em UTF-8 e conferido.",
        ),
        (
            "Acesso à pasta de projetos",
            "Acesso",
            1,
            "Normal",
            27,
            "Aguardando",
            "A pasta não aparece no explorador.",
            "Aguardando aprovação do gestor.",
        ),
        (
            "Teclado com falha intermitente",
            "Hardware",
            4,
            "Baixa",
            14,
            "Aberto",
            "A tecla de espaço falha ao digitar.",
            "",
        ),
        (
            "Wi-Fi instável no auditório",
            "Redes",
            3,
            "Alta",
            5,
            "Em atendimento",
            "A chamada de vídeo cai durante as reuniões.",
            "Verificando a cobertura na sala.",
        ),
        (
            "Impressora da recepção offline",
            "Impressão",
            2,
            "Crítica",
            2,
            "Em atendimento",
            "A equipe não consegue emitir fichas.",
            "Atendimento iniciado no local.",
        ),
        (
            "Configurar tela para reunião",
            "Hardware",
            1,
            "Normal",
            1,
            "Aberto",
            "Preciso duplicar a tela do notebook no projetor.",
            "",
        ),
    ]
    for i, (title, category, asset, priority, age, status, body, note) in enumerate(
        examples
    ):
        opened = now - age * 3600
        closed = opened + [3, 10, 2][i] * 3600 if i < 3 else None
        tid = conn.execute(
            """INSERT INTO tickets(title,body,category,priority,status,owner,agent,asset,opened,closed,rating)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                title,
                body,
                category,
                priority,
                status,
                admin,
                admin if note else None,
                asset,
                opened,
                closed,
                [5, 4, 5][i] if closed else None,
            ),
        ).lastrowid
        conn.execute(
            "INSERT INTO events(ticket,author,message,created) VALUES(?,?,?,?)",
            (tid, admin, "Chamado aberto", opened),
        )
        if note:
            conn.execute(
                "INSERT INTO events(ticket,author,message,created) VALUES(?,?,?,?)",
                (tid, admin, status + " · " + note, closed or opened + 900),
            )
    for title, body in [
        (
            "Como abrir um bom chamado?",
            "Descreva o que esperava e o que aconteceu. Inclua o horário, o patrimônio e o impacto na equipe. Remova senhas e dados pessoais de capturas de tela.",
        ),
        (
            "A impressora está offline",
            "Confira o nome da impressora selecionada, o papel e as mensagens no visor. Registre o código exibido e informe se outros colegas também estão sem imprimir.",
        ),
        (
            "Qual prioridade escolher?",
            "Crítica para uma operação inteira parada. Alta quando uma equipe está bloqueada. Normal para uma falha individual. Baixa para dúvidas e melhorias planejadas.",
        ),
    ]:
        conn.execute("INSERT INTO articles(title,body) VALUES(?,?)", (title, body))
