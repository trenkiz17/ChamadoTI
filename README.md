# ChamadoTI

Central de suporte local feita em **Python, Flask e SQLite**. O time de TI pode acompanhar uma falha desde o primeiro relato até a confirmação da solução e consultar o histórico por equipamento.

![Painel do ChamadoTI com dados fictícios](docs/painel.png)

## Comece em três passos

1. Instale o Python 3.11 ou superior. Baixe o projeto pelo botão **Code → Download ZIP** e extraia a pasta.
2. No Windows, execute **iniciar.bat**. Na primeira execução, o instalador precisa de internet para baixar as dependências.
3. Abra **http://127.0.0.1:5000** e crie seu administrador. Deixe a opção de exemplos marcada para começar com oito chamados, quatro equipamentos e três artigos. Não existe senha padrão.

### Pelo terminal no Linux ou macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

No Windows, substitua os dois primeiros comandos por `py -3 -m venv .venv` e `.venv\Scripts\activate.bat` no Prompt de Comando. Encerre o servidor com Ctrl+C.

## Roteiro de demonstração

- Em **Equipamentos**, abra o histórico de PR-008. Veja a ocorrência anterior e o chamado atual da impressora.
- No **Kanban**, abra o cartão da impressora. Adicione uma nota interna com sua hipótese e registre a solução pública ao selecionar **Resolvido**.
- Em **Relatórios**, filtre por Impressão. Compare o tempo médio com o prazo, exporte o CSV ou imprima em PDF.
- Em **Equipe**, crie um solicitante e um técnico. Use janelas com sessões distintas para testar os dois lados do atendimento.

| Perfil | Acesso |
|---|---|
| Solicitante | Abre e consulta os próprios chamados, comenta, envia anexos, reabre e avalia. Consulta artigos e exporta os próprios registros. |
| Técnico | Acompanha toda a fila, atribui responsáveis, registra notas internas, resolve chamados, cadastra equipamentos e publica artigos. |
| Administrador | Também cria contas e define o perfil de cada novo usuário. |

Clique no nome do usuário para alterar a senha. A equipe vê as notas internas e seus anexos. PNG, JPG e TXT de até 1 MiB são aceitos por extensão. Use apenas arquivos confiáveis e fictícios.

## Regras de atendimento

A prioridade atual define o prazo em horas corridas desde a abertura. Crítica tem 4 h, alta 8 h, normal 24 h e baixa 48 h. A espera não pausa a contagem. A reabertura mantém a data inicial, registra o motivo e permite uma nova avaliação depois da próxima resolução.

O painel calcula a taxa de cumprimento do SLA sobre os chamados resolvidos. O tempo médio considera o intervalo entre abertura e resolução. Apenas avaliações recebidas entram na média. Os horários são exibidos em UTC−3. Atualize a página para recalcular os prazos.

## Como funciona

- `app.py` concentra as rotas, permissões, cálculo de prazo e relatórios. As páginas são renderizadas com Jinja e CSS responsivo.
- `schema.sql` define usuários, equipamentos, chamados, histórico e artigos. A versão de cada atendimento evita sobrescrever alterações simultâneas da equipe.
- `demo.py` gera dados opcionais na configuração inicial.
- `instance/` armazena a base e a chave da sessão localmente. Nunca publique essa pasta. Para fazer backup, pare o servidor e guarde uma cópia privada da pasta.

**Escopo de portfólio.** A aplicação roda no próprio computador. Não exponha o servidor de desenvolvimento à internet. Para operação real ainda seriam necessários implantação adequada, política de privacidade, revisão de acesso, verificação dos arquivos enviados, recuperação de contas e rotinas de backup.

## Testes

Com o ambiente virtual ativo, rode os comandos na raiz do projeto.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
```

A suíte usa bases temporárias isoladas. Ela cobre o ciclo de atendimento, conflitos de edição, permissões de usuários, anexos, filtros, cálculo de SLA, troca de senha e encerramento de sessão.
