# Analisador de funis

Ferramenta interna da **REDNA** para mapear o que um funil de vendas mostra no HTML público.

Colas um URL (ou alguns). A ferramenta lê a página e as ligações óbvias no mesmo sítio — início, oferta/landing, formulário, checkout, obrigado — e devolve:

- **o que existe:** oferta, captura (e-mail/formulário), checkout/pagamento, prova (testemunhos/casos), CTA
- **o que falta ou está quebrado:** oferta pouco clara, sem captura, sem prova, fuga entre passos, ligações que falham
- **potencial:** só qualitativo, por exemplo «há oferta e captura, falta prova»

Não inventa taxas de conversão, receita nem tráfego. Se um passo não está no HTML ou nas ligações, diz que **não o viu**.

## O que esta versão não faz

- Não faz outreach, não envia e-mail, não lê Instagram nem listas de seguidores
- Não executa JavaScript: sítios que só injetam conteúdo no browser podem parecer vazios
- Não segue redes sociais nem anfitriões locais (`localhost`, IPs privados)
- Não estima números. Evidência = o que está no HTML lido

## Requisitos

- Python 3.12+

## Como correr localmente

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Interface web

```bash
python -m app
```

Abre [http://127.0.0.1:8000](http://127.0.0.1:8000), cola o URL e carrega em **Analisar**.

Em alternativa:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Linha de comandos

```bash
python -m app.cli https://exemplo.pt
python -m app.cli --json https://exemplo.pt/oferta https://exemplo.pt/contacto
```

## Testes

```bash
pytest
```

Os testes usam HTML de exemplo (sem rede) para o mapa do funil, lacunas e o contrato de «sem métricas inventadas».

## Limites desta versão

- No máximo 5 URLs de partida e 8 páginas lidas
- Só o mesmo anfitrião (com ou sem `www`)
- Tempo limite de 12 segundos por página
- Análise heurística: um testemunho sem marcação óbvia pode passar despercebido; um botão vago pode não contar como CTA

## Estrutura

```
app/           núcleo (leitura, parse, análise, API, CLI)
app/static/    interface
tests/         testes e fixtures HTML
```

Uso interno REDNA. Não é um clone de outras marcas nem um produto de auditoria pública.
