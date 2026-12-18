# Currículo adaptado à vaga — Benedito (v2)
# Abas: gerar currículo | buscar vagas | histórico
import json
import re
import unicodedata
import urllib.parse
from datetime import date
from pathlib import Path

import streamlit as st

try:
    import requests
except ImportError:
    requests = None

PASTA = Path(__file__).parent

# Requisitos comuns de vagas, para mostrar o que falta no banco
REQUISITOS_COMUNS = [
    "excel", "power bi", "sap", "erp", "crm", "salesforce", "sql",
    "inglês fluente", "espanhol", "cnh", "veículo próprio",
    "gestão de pessoas", "treinamento", "negociação", "prospecção",
    "carteira de clientes", "sell in", "sell out", "estoque", "inventário",
    "logística reversa", "roteirização", "auditoria", "indicadores",
    "metas", "relatórios", "apresentações", "planejamento estratégico",
    "orçamento", "custos", "margem", "precificação", "concorrência",
    "pesquisa de mercado", "e-commerce", "redes sociais", "google analytics",
]


def sem_acento(texto):
    texto = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def carregar_banco():  # sem cache: banco.json novo entra na hora
    with open(PASTA / "banco.json", encoding="utf-8") as f:
        return json.load(f)


def baixar_texto_do_link(url):
    if requests is None:
        return ""
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        html = re.sub(r"<script.*?</script>", " ", r.text, flags=re.S | re.I)
        html = re.sub(r"<style.*?</style>", " ", html, flags=re.S | re.I)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
    except Exception:
        return ""


def termo_na_vaga(vaga, palavra):
    termo = sem_acento(palavra).strip()
    if termo.endswith("coes"):
        padrao = re.escape(termo[:-4] + "cao") + "|" + re.escape(termo)
    elif termo.endswith("ores"):
        padrao = re.escape(termo[:-2]) + r"(?:es)?"
    elif termo.endswith("cao"):
        padrao = re.escape(termo) + "|" + re.escape(termo[:-3] + "coes")
    elif termo.endswith("s"):
        padrao = re.escape(termo[:-1]) + r"s?"
    else:
        padrao = re.escape(termo) + r"s?"
    return re.search(r"\b(?:" + padrao + r")\b", vaga) is not None


def analisar(banco, texto_vaga):
    vaga = sem_acento(texto_vaga)
    todas = []
    for exp in banco["experiencias"]:
        for palavra in exp["palavras_chave"]:
            if palavra not in todas:
                todas.append(palavra)
    cobertas = [p for p in todas if termo_na_vaga(vaga, p)]
    # requisitos da vaga: termos do banco + requisitos comuns citados
    citados = list(cobertas)
    for req in REQUISITOS_COMUNS:
        if termo_na_vaga(vaga, req) and sem_acento(req) not in [sem_acento(c) for c in citados]:
            citados.append(req)
    faltantes = [r for r in citados if r not in cobertas]
    nota = round(100 * len(cobertas) / len(citados)) if citados else 0
    return cobertas, faltantes, nota


def montar_resumo(banco, cobertas):
    if cobertas:
        return (banco["resumo_base"] + " Experiência diretamente relacionada a: "
                + ", ".join(cobertas[:8]) + ".")
    return banco["resumo_base"]


def reescrever_com_ia(chave, banco, texto_vaga):
    """Reescreve o resumo na linguagem da vaga usando Gemini (opcional)."""
    if not chave or requests is None:
        return None
    prompt = (
        "Reescreva o resumo profissional abaixo em português, em até 5 linhas, "
        "usando as palavras-chave da vaga, SEM inventar nenhuma experiência, "
        "cargo ou número que não esteja no resumo original. Seja direto, sem "
        "firula corporativa.\n\nRESUMO ORIGINAL:\n" + banco["resumo_base"]
        + "\n\nVAGA:\n" + texto_vaga[:4000])
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-2.0-flash:generateContent",
            params={"key": chave},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=40)
        dados = r.json()
        if "candidates" not in dados:
            st.warning("A IA respondeu com erro: " + str(dados)[:300])
            return None
        return dados["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as erro:
        st.warning(f"Não consegui falar com a IA: {erro}")
        return None


def carta_apresentacao(banco, empresa, cargo, cobertas):
    termos = ", ".join(cobertas[:5]) if cobertas else "merchandising e gestão de equipes de campo"
    return (
        f"Prezados,\n\n"
        f"Meu nome é {banco['nome']}, sou Coordenador de Marketing/Merchandising "
        f"em Poços de Caldas/MG e me candidato à vaga de {cargo}"
        + (f" na {empresa}" if empresa else "") + ".\n\n"
        f"Coordeno equipes de promotores em MG/SP, com auditorias de ponto de venda, "
        f"acompanhamento de metas e indicadores e automações internas com Python e "
        f"inteligência artificial. Minha experiência se relaciona diretamente com: "
        f"{termos}.\n\n"
        f"Tenho pós-graduação em Inteligência Artificial e em Marketing Digital, e "
        f"tecnólogo em Marketing. Fico à disposição para uma conversa.\n\n"
        f"Atenciosamente,\n{banco['nome']}\n"
        f"{banco.get('telefone', '')} | {banco.get('email', '')}\n{banco['linkedin']}")


def gerar_pdf(banco, resumo, experiencias):
    from fpdf import FPDF
    pdf = FPDF(format="A4")
    pdf.set_margins(16, 13, 16)
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    AZUL = (31, 78, 120)
    CINZA = (90, 90, 90)

    def limpo(t):
        return str(t).encode("latin-1", "replace").decode("latin-1")

    def texto(t, tamanho=11, estilo="", altura=6, cor=(0, 0, 0), recuo=0):
        pdf.set_font("helvetica", estilo, tamanho)
        pdf.set_text_color(*cor)
        pdf.set_x(pdf.l_margin + recuo)
        pdf.multi_cell(0, altura, limpo(t), new_x="LMARGIN", new_y="NEXT")

    def secao(titulo):
        pdf.ln(4)
        texto(" ".join(titulo), 11, "B", 7, AZUL)
        pdf.set_draw_color(*AZUL)
        pdf.set_line_width(0.25)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)

    texto(banco["nome"], 20, "B", 10, AZUL)
    contato = banco["cidade"]
    if banco.get("telefone"):
        contato += "  |  " + banco["telefone"]
    if banco.get("email"):
        contato += "  |  " + banco["email"]
    texto(contato, 10, "", 5, CINZA)
    texto(banco["linkedin"], 10, "", 5, CINZA)

    secao("RESUMO")
    texto(resumo, 10, "", 5)

    secao("EXPERIÊNCIA PROFISSIONAL")
    for exp in experiencias:
        texto(exp["cargo"], 11, "B", 5.5)
        texto(f"{exp['empresa']}  |  {exp['periodo']}  |  {exp['local']}",
              10, "I", 5, CINZA)
        for atividade in exp["atividades"]:
            texto("-  " + atividade, 10, "", 5, recuo=4)
        pdf.ln(1)

    secao("FORMAÇÃO")
    for item in banco["formacao"]:
        texto("-  " + item, 10, "", 5, recuo=4)

    secao("HABILIDADES")
    texto(", ".join(banco["habilidades"]) + ".", 10, "", 5)
    return bytes(pdf.output())


def buscar_vagas_gupy(termo, limite=30):
    if requests is None:
        return []
    try:
        r = requests.get(
            "https://portal.gupy.io/api/job-search/jobs",
            params={"jobName": termo, "limit": limite, "offset": 0},
            timeout=25, headers={"User-Agent": "Mozilla/5.0"})
        return r.json().get("data", [])
    except Exception:
        return []


def buscar_vagas_remotive(termo, limite=20):
    """Vagas remotas do Remotive (API pública, sem chave)."""
    if requests is None:
        return []
    try:
        r = requests.get("https://remotive.com/api/remote-jobs",
                         params={"search": termo, "limit": limite},
                         timeout=25, headers={"User-Agent": "Mozilla/5.0"})
        return r.json().get("jobs", [])
    except Exception:
        return []


def historico():
    if "historico" not in st.session_state:
        st.session_state.historico = []
    return st.session_state.historico


def registrar(empresa, cargo, link, nota):
    historico().append({
        "data": date.today().isoformat(),
        "empresa": empresa, "cargo": cargo, "link": link, "aderencia": nota,
    })


def aba_gerar(banco, chave_ia):
    st.write("Cole o texto da vaga ou o link. O programa cruza com seu banco, "
             "mostra a aderência e gera o PDF, a carta e os textos da Gupy.")
    empresa = st.text_input("Empresa (para a carta e o histórico)")
    cargo = st.text_input("Cargo da vaga")
    link = st.text_input("Link da vaga (opcional)")
    texto_vaga = st.text_area("Texto da vaga", height=200,
                              placeholder="Cole aqui a descrição completa da vaga...")

    if st.button("Analisar e gerar currículo", type="primary"):
        if link.strip() and len(texto_vaga.strip()) < 100:
            baixado = baixar_texto_do_link(link.strip())
            if len(baixado) > len(texto_vaga):
                texto_vaga = baixado
        if len(texto_vaga.strip()) < 50:
            st.error("Cole o texto da vaga (o link sozinho nem sempre abre).")
            return

        cobertas, faltantes, nota = analisar(banco, texto_vaga)
        resumo = montar_resumo(banco, cobertas)
        if chave_ia:
            reescrito = reescrever_com_ia(chave_ia, banco, texto_vaga)
            if reescrito:
                resumo = reescrito
                st.info("Resumo reescrito com IA na linguagem da vaga. Confira "
                        "se está tudo verdade antes de enviar.")

        st.subheader(f"Aderência: {nota}%")
        st.progress(nota / 100)
        if cobertas:
            st.success(f"Você cobre {len(cobertas)} termos: " + ", ".join(cobertas))
        if faltantes:
            st.warning("A vaga pede e seu banco não cobre: " + ", ".join(faltantes)
                       + ". Se você tem isso e não está no banco, me avise para incluir.")

        st.subheader("Resumo gerado")
        st.write(resumo)

        pdf = gerar_pdf(banco, resumo, banco["experiencias"])
        st.download_button("⬇️ Baixar currículo em PDF", data=pdf,
                           file_name="curriculo-benedito.pdf",
                           mime="application/pdf")

        st.subheader("Carta de apresentação")
        st.text_area("Carta", carta_apresentacao(banco, empresa, cargo or "a vaga", cobertas),
                     height=220)

        st.subheader("Textos para colar na Gupy")
        st.text_area("Campo Habilidades", ", ".join(banco["habilidades"]), height=80)
        experiencias_texto = "\n\n".join(
            f"{e['cargo']} - {e['empresa']} ({e['periodo']})\n"
            + "\n".join("- " + a for a in e["atividades"])
            for e in banco["experiencias"])
        st.text_area("Campo Experiências", experiencias_texto, height=240)
        st.text_area("Campo Sobre você", resumo, height=110)

        if st.button("✅ Marcar como candidatura enviada"):
            registrar(empresa, cargo, link, nota)
            st.success("Guardado no histórico. Baixe o backup na aba Histórico.")


def aba_buscar(banco):
    st.write("Varre o portal da Gupy (todas as empresas) pelos termos abaixo e "
             "calcula sua aderência em cada vaga. O LinkedIn não permite varredura "
             "automática sem risco de bloquear sua conta, então gero os links de "
             "busca prontos para você abrir logado.")
    termos = st.text_input(
        "Termos de busca (separados por vírgula)",
        "merchandising, trade marketing, coordenador de promotores, supervisor de merchandising")
    st.markdown(
        "<style>.botao-pocos button{background-color:#FFD400 !important;"
        "color:#000 !important;font-weight:bold !important;font-size:18px !important;"
        "border:2px solid #B8860B !important;border-radius:10px !important;"
        "padding:12px !important;width:100% !important}</style>",
        unsafe_allow_html=True)
    if "filtro_vagas" not in st.session_state:
        st.session_state.filtro_vagas = "Todas"
    col_pocos = st.container()
    with col_pocos:
        st.markdown('<div class="botao-pocos">', unsafe_allow_html=True)
        if st.button("🟡 VARRER VAGAS EM POÇOS DE CALDAS", key="btn_pocos"):
            st.session_state.filtro_vagas = "Poços de Caldas"
        st.markdown("</div>", unsafe_allow_html=True)
    filtro = st.radio("Mostrar", ["Todas", "Poços de Caldas", "Remotas ou MG", "Só remotas"],
                      horizontal=True, key="filtro_vagas")

    if st.button("🔎 Varrer vagas", type="primary"):
        vagas = []
        vistos = set()
        lista_termos = [t.strip() for t in termos.split(",") if t.strip()]
        if filtro == "Poços de Caldas":
            lista_termos = lista_termos + ["Poços de Caldas"]
        for termo in lista_termos:
            for vaga in buscar_vagas_gupy(termo):
                if vaga["id"] not in vistos:
                    vistos.add(vaga["id"])
                    vagas.append(vaga)
        resultado = []
        for vaga in vagas:
            texto = (vaga.get("name", "") + " " + (vaga.get("description") or "")
                     + " " + (vaga.get("prerequisites") or ""))
            texto = re.sub(r"<[^>]+>", " ", texto)
            _, _, nota = analisar(banco, texto)
            resultado.append((nota, vaga))
        resultado.sort(key=lambda x: -x[0])
        st.session_state.vagas = resultado

    for nota, vaga in st.session_state.get("vagas", []):
        remoto = vaga.get("workplaceType") == "remote"
        mg = sem_acento(vaga.get("state", "")) in ("minas gerais", "mg")
        pocos = "pocos de caldas" in sem_acento(vaga.get("city", ""))
        if filtro == "Poços de Caldas" and not pocos:
            continue
        if filtro == "Só remotas" and not remoto:
            continue
        if filtro == "Remotas ou MG" and not (remoto or mg):
            continue
        ja_enviou = any(h["link"] == vaga.get("jobUrl") for h in historico())
        st.markdown(
            f"**{nota}%** — [{vaga['name'].strip()}]({vaga.get('jobUrl', '')})  \n"
            f"{vaga.get('careerPageName', '')} | {vaga.get('city', '')}/{vaga.get('state', '')} "
            f"| {'remoto' if remoto else vaga.get('workplaceType', '')}"
            + ("  \n✅ **já enviada**" if ja_enviou else ""))
        if not ja_enviou and st.button("Marcar enviada", key=f"env-{vaga['id']}"):
            registrar(vaga.get("careerPageName", ""), vaga["name"].strip(),
                      vaga.get("jobUrl", ""), nota)
            st.rerun()

    st.subheader("Buscas prontas no LinkedIn")
    for termo in [t.strip() for t in termos.split(",") if t.strip()]:
        q = urllib.parse.quote(termo)
        st.markdown(f"- [{termo} — Brasil](https://www.linkedin.com/jobs/search/?keywords={q}&location=Brasil)"
                    f" | [remoto](https://www.linkedin.com/jobs/search/?keywords={q}&f_WT=2)"
                    f" | [Poços de Caldas](https://www.linkedin.com/jobs/search/?keywords={q}&location=Po%C3%A7os%20de%20Caldas%2C%20Minas%20Gerais%2C%20Brasil)")

    st.subheader("Buscas prontas em outros sites")
    st.write("Esses sites não têm busca automática liberada, então gero os links "
             "já com seu termo e com Poços de Caldas. É só abrir e olhar.")
    for termo in [t.strip() for t in termos.split(",") if t.strip()]:
        q = urllib.parse.quote(termo)
        qp = urllib.parse.quote(termo + " Poços de Caldas")
        st.markdown(
            f"**{termo}**  \n"
            f"[Indeed](https://br.indeed.com/jobs?q={q}&l=Po%C3%A7os+de+Caldas%2C+MG) | "
            f"[Catho](https://www.catho.com.br/vagas/{q}/pocos-de-caldas-mg/) | "
            f"[InfoJobs](https://www.infojobs.com.br/vagas-de-emprego-em-pocos-de-caldas,-mg.aspx) | "
            f"[Vagas.com](https://www.vagas.com.br/vagas-de-{q}-em-pocos-de-caldas) | "
            f"[Trabalha Brasil](https://www.trabalhabrasil.com.br/vagas-empregos-em-pocos-de-caldas-mg/{q}) | "
            f"[Google Empregos](https://www.google.com/search?q=vagas+{qp})")

    st.subheader("Vagas remotas do Remotive")
    if st.button("🌎 Varrer vagas remotas"):
        achadas = []
        for termo in [t.strip() for t in termos.split(",") if t.strip()]:
            for vaga in buscar_vagas_remotive(termo):
                texto = re.sub(r"<[^>]+>", " ", vaga.get("description") or "")
                _, _, nota = analisar(banco, vaga.get("title", "") + " " + texto)
                achadas.append((nota, vaga))
        achadas.sort(key=lambda x: -x[0])
        st.session_state.vagas_remotive = achadas
    for nota, vaga in st.session_state.get("vagas_remotive", []):
        st.markdown(f"**{nota}%** — [{vaga.get('title', '')}]({vaga.get('url', '')})  \n"
                    f"{vaga.get('company_name', '')} | remoto | {vaga.get('candidate_required_location', '')}")


def aba_historico():
    st.write("Candidaturas que você marcou como enviadas. O Streamlit gratuito "
             "apaga a memória quando o app dorme, então baixe o backup e "
             "reimporte quando precisar.")
    hist = historico()
    if hist:
        st.dataframe(hist, use_container_width=True)
    else:
        st.info("Nenhuma candidatura registrada ainda.")
    st.download_button("⬇️ Baixar backup do histórico",
                       data=json.dumps(hist, ensure_ascii=False, indent=2),
                       file_name="historico-candidaturas.json",
                       mime="application/json")
    arquivo = st.file_uploader("Importar backup do histórico", type="json")
    if arquivo is not None:
        try:
            st.session_state.historico = json.load(arquivo)
            st.success("Histórico importado.")
        except Exception:
            st.error("Arquivo inválido.")


def main():
    st.set_page_config(page_title="Currículo adaptado à vaga", layout="centered")
    st.title("Currículo adaptado à vaga")
    banco = carregar_banco()
    chave_ia = st.sidebar.text_input(
        "Chave de IA Gemini (opcional, para reescrever o resumo)",
        type="password",
        help="Gratuita em aistudio.google.com. Sem chave, o programa usa o resumo padrão.")
    if not chave_ia:
        try:
            chave_ia = st.secrets.get("GEMINI_API_KEY", "")
        except Exception:
            chave_ia = ""
    if chave_ia:
        st.sidebar.success("✅ Chave de IA carregada")
    else:
        st.sidebar.info("Sem chave de IA: resumo padrão")
    aba1, aba2, aba3 = st.tabs(["📄 Gerar currículo", "🔎 Buscar vagas", "🗂️ Histórico"])
    with aba1:
        aba_gerar(banco, chave_ia)
    with aba2:
        aba_buscar(banco)
    with aba3:
        aba_historico()


if __name__ == "__main__":
    main()
