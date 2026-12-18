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


@st.cache_data
def carregar_banco():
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


def analisar(banco, texto_vaga):
    vaga = sem_acento(texto_vaga)
    todas = []
    for exp in banco["experiencias"]:
        for palavra in exp["palavras_chave"]:
            if palavra not in todas:
                todas.append(palavra)
    cobertas = [p for p in todas if sem_acento(p) in vaga]
    # ordena experiencias pela quantidade de palavras da vaga que cobrem
    pontuadas = []
    for exp in banco["experiencias"]:
        pontos = sum(1 for p in exp["palavras_chave"] if sem_acento(p) in vaga)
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
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def texto(t, tamanho=11, estilo="", altura=6):
        pdf.set_font("helvetica", estilo, tamanho)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, altura, t.encode("latin-1", "replace").decode("latin-1"),
                       new_x="LMARGIN", new_y="NEXT")

    texto(banco["nome"], 16, "B", 8)
    contato = banco["cidade"]
    if banco.get("telefone"):
        contato += " | " + banco["telefone"]
    if banco.get("email"):
        contato += " | " + banco["email"]
    texto(contato, 10)
    texto(banco["linkedin"], 10)
    pdf.ln(4)
    texto("RESUMO", 12, "B", 7)
    texto(resumo)
    pdf.ln(3)
    texto("EXPERIÊNCIA PROFISSIONAL", 12, "B", 7)
    for exp in experiencias:
        texto(f"{exp['cargo']} - {exp['empresa']} ({exp['periodo']})", 11, "B")
        texto(exp["local"], 10)
        for atividade in exp["atividades"]:
            texto("- " + atividade)
        pdf.ln(2)
    texto("FORMAÇÃO", 12, "B", 7)
    for item in banco["formacao"]:
        texto("- " + item)
    pdf.ln(3)
    texto("HABILIDADES", 12, "B", 7)
    texto(", ".join(banco["habilidades"]) + ".")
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

        pdf = gerar_pdf(banco, resumo, experiencias)
        st.download_button("⬇️ Baixar currículo em PDF", data=pdf,
                           file_name="curriculo-benedito.pdf",
                           mime="application/pdf")

        st.subheader("Textos para colar na Gupy")
        st.text_area("Campo Habilidades", ", ".join(banco["habilidades"]),
                     height=80)
        experiencias_texto = "\n\n".join(
            f"{e['cargo']} - {e['empresa']} ({e['periodo']})\n"
            + "\n".join("- " + a for a in e["atividades"])
            for e in experiencias)
        st.text_area("Campo Experiências", experiencias_texto, height=240)
        st.text_area("Campo Sobre você", resumo, height=110)


if __name__ == "__main__":
    main()
