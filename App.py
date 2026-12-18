# Currículo adaptado à vaga — Benedito
# Cole o texto da vaga (ou o link), o programa cruza com o banco de
# experiências, mostra a aderência e gera o PDF + textos para a Gupy.
import io
import json
import re
import unicodedata
from pathlib import Path

import streamlit as st

try:
    import requests
except ImportError:
    requests = None

PASTA = Path(__file__).parent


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
        html = r.text
        html = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
        html = re.sub(r"<style.*?</style>", " ", html, flags=re.S | re.I)
        texto = re.sub(r"<[^>]+>", " ", html)
        return re.sub(r"\s+", " ", texto).strip()
    except Exception:
        return ""


def termo_na_vaga(vaga, palavra):
    # Casa a palavra inteira (singular ou plural), para "ia" não casar
    # dentro de "confeitaria" nem "meta" dentro de "metal".
    termo = sem_acento(palavra).strip()
    if termo.endswith("coes"):  # operações / operação
        padrao = re.escape(termo[:-4] + "cao") + "|" + re.escape(termo)
    elif termo.endswith("ores"):  # promotores / promotor
        padrao = re.escape(termo[:-2]) + r"(?:es)?"
    elif termo.endswith("cao"):  # execução / execuções
        padrao = re.escape(termo) + "|" + re.escape(termo[:-3] + "coes")
    elif termo.endswith("s"):  # relatórios / relatório, metas / meta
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
    # ordena experiencias pela quantidade de palavras da vaga que cobrem
    pontuadas = []
    for exp in banco["experiencias"]:
        pontos = sum(1 for p in exp["palavras_chave"] if termo_na_vaga(vaga, p))
        pontuadas.append((pontos, exp))
    pontuadas.sort(key=lambda x: -x[0])
    return cobertas, [e for _, e in pontuadas]


def montar_resumo(banco, cobertas):
    if cobertas:
        return (banco["resumo_base"] + " Experiência diretamente relacionada a: "
                + ", ".join(cobertas[:8]) + ".")
    return banco["resumo_base"]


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


def main():
    st.set_page_config(page_title="Currículo adaptado à vaga", layout="centered")
    st.title("Currículo adaptado à vaga")
    st.write("Cole o texto da vaga ou o link. O programa cruza com seu banco "
             "de experiências e gera o PDF e os textos para colar na Gupy.")
    banco = carregar_banco()

    link = st.text_input("Link da vaga (opcional)")
    texto_vaga = st.text_area("Texto da vaga", height=220,
                              placeholder="Cole aqui a descrição completa da vaga...")

    if st.button("Analisar e gerar currículo", type="primary"):
        if link.strip() and len(texto_vaga.strip()) < 100:
            baixado = baixar_texto_do_link(link.strip())
            if len(baixado) > len(texto_vaga):
                texto_vaga = baixado
        if len(texto_vaga.strip()) < 50:
            st.error("Cole o texto da vaga (o link sozinho nem sempre abre, "
                     "a Gupy costuma bloquear leitura automática).")
            return

        cobertas, experiencias = analisar(banco, texto_vaga)
        resumo = montar_resumo(banco, cobertas)

        st.subheader("Aderência")
        if cobertas:
            st.success(f"Seu banco cobre {len(cobertas)} termos da vaga: "
                       + ", ".join(cobertas))
        else:
            st.warning("Nenhum termo do banco apareceu na vaga. Confira se "
                       "colou a descrição completa.")

        st.subheader("Resumo gerado")
        st.write(resumo)

        pdf = gerar_pdf(banco, resumo, banco["experiencias"])
        st.download_button("⬇️ Baixar currículo em PDF", data=pdf,
                           file_name="curriculo-benedito.pdf",
                           mime="application/pdf")

        st.subheader("Textos para colar na Gupy")
        st.text_area("Campo Habilidades", ", ".join(banco["habilidades"]),
                     height=80)
        experiencias_texto = "\n\n".join(
            f"{e['cargo']} - {e['empresa']} ({e['periodo']})\n"
            + "\n".join("- " + a for a in e["atividades"])
            for e in banco["experiencias"])
        st.text_area("Campo Experiências", experiencias_texto, height=240)
        st.text_area("Campo Sobre você", resumo, height=110)


if __name__ == "__main__":
    main()
