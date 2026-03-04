from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from openpyxl import Workbook
from openpyxl.styles import PatternFill
from datetime import datetime, timedelta
import time
import re
import traceback


def iniciar_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    return webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )


def boss_morto(driver, nome):
    try:
        campo = driver.find_element(By.XPATH, "//input[contains(@placeholder,'boss')]")
        campo.clear()
        campo.send_keys(nome)
        time.sleep(0.5)

        linha = driver.find_element(
            By.XPATH,
            f"//tr[td[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'{nome}')]]"
        )

        mortes = linha.find_elements(By.TAG_NAME, "td")[1].text.replace("x", "").strip()
        return mortes.isdigit() and int(mortes) > 0

    except Exception:
        return False


def _emit_progress(progress_callback, **payload):
    if progress_callback:
        progress_callback(payload)


def extrair_maior_skill_geral(driver):
    skills_alvo = [
        "Axe Fighting",
        "Club Fighting",
        "Distance Fighting",
        "Fist Fighting",
        "Magic Level",
    ]

    maior_skill_nome = "Não encontrado"
    maior_skill_valor = "Não encontrado"

    for skill_nome in skills_alvo:
        try:
            valor_skill = driver.find_element(
                By.XPATH,
                f"//td[normalize-space()='{skill_nome}']/following-sibling::td[1]"
            ).text.strip()

            valor_numerico = int(valor_skill)

            if maior_skill_nome == "Não encontrado" or valor_numerico > int(maior_skill_valor):
                maior_skill_nome = skill_nome
                maior_skill_valor = str(valor_numerico)

        except Exception:
            continue

    return maior_skill_nome, maior_skill_valor


def limpar_vocacao(vocacao_bruta, mundo_personagem):
    if not vocacao_bruta:
        return "Não encontrado"

    vocacoes_validas = [
        "Sorcerer",
        "Druid",
        "Paladin",
        "Knight",
        "Monk",
        "Nenhum",
    ]

    for vocacao in vocacoes_validas:
        if re.search(rf'\b{re.escape(vocacao)}\b', vocacao_bruta, flags=re.IGNORECASE):
            return vocacao

    partes = [parte.strip() for parte in vocacao_bruta.split(",") if parte.strip()]
    partes_filtradas = []

    for parte in partes:
        parte_lower = parte.lower()

        if parte_lower in {"masculino", "feminino"}:
            continue

        if mundo_personagem and parte_lower == mundo_personagem.lower():
            continue

        partes_filtradas.append(parte)

    if partes_filtradas:
        return ", ".join(partes_filtradas)

    return "Não encontrado"




def _extrair_valor_numerico(texto):
    texto_limpo = texto.strip().replace('.', '').replace(',', '')
    match_valor = re.search(r'\d+', texto_limpo)
    return match_valor.group(0) if match_valor else "Não encontrado"


def extrair_bid_card(card_element):
    try:
        for rotulo in ["Current Bid:", "Minimum Bid:"]:
            try:
                span_bid = card_element.find_element(
                    By.XPATH,
                    f".//div[span[normalize-space()='{rotulo}']]/span[2]"
                )
                valor = _extrair_valor_numerico(span_bid.text)
                if valor != "Não encontrado":
                    return valor
            except Exception:
                continue

    except Exception:
        pass

    return "Não encontrado"


def extrair_bid_personagem(driver):
    for rotulo in ["Current Bid:", "Minimum Bid:"]:
        try:
            span_bid = driver.find_element(
                By.XPATH,
                f"//div[span[normalize-space()='{rotulo}']]/span[2]"
            )
            valor = _extrair_valor_numerico(span_bid.text)
            if valor != "Não encontrado":
                return valor
        except Exception:
            continue

    return "Não encontrado"




def _parse_data_encerramento(valor_data):
    if not valor_data or valor_data == "Não encontrado":
        return None

    formatos = [
        "%b %d, %Y, %I:%M %p",
        "%B %d, %Y, %I:%M %p",
    ]

    for fmt in formatos:
        try:
            return datetime.strptime(valor_data.strip(), fmt)
        except Exception:
            continue

    return None


def _ordenar_personagens_por_data(personagens):
    return sorted(
        personagens,
        key=lambda p: (_parse_data_encerramento(p[10]) is None, _parse_data_encerramento(p[10]) or datetime.max)
    )


def _formatar_contagem_regressiva(valor_data):
    data = _parse_data_encerramento(valor_data)
    if not data:
        return "Não encontrado"

    delta = data - datetime.now()
    if delta.total_seconds() <= 0:
        return "Encerrado"

    dias = delta.days
    horas, resto = divmod(delta.seconds, 3600)
    minutos = resto // 60
    return f"{dias}d {horas}h {minutos}m"


def _formula_contagem_regressiva_excel(linha):
    celula_data = f"L{linha}"
    return (
        f'=IF(ISNUMBER({celula_data}),' 
        f'IF({celula_data}<=NOW(),"Encerrado",'
        f'TEXT(INT({celula_data}-NOW()),"0")&"d "&'
        f'TEXT(INT(MOD(({celula_data}-NOW())*24,24)),"0")&"h "&'
        f'TEXT(INT(MOD(({celula_data}-NOW())*1440,60)),"0")&"m"),'
        f'"Não encontrado")'
    )

def exportar_planilha(personagens, mundo_nome, level_minimo, filtro_vocacao_nome=""):
    wb = Workbook()
    wb.calculation.fullCalcOnLoad = True
    ws = wb.active
    ws.title = "Resultados"

    ws.append([
        "ID",
        "Nome",
        "Mundo",
        "Vocação",
        "Level",
        "Skill",
        "Skill Considerada",
        "RB",
        "SW",
        "Bosses disponíveis",
        "Bid (Minimum/Current)",
        "Data Encerramento",
        "Contagem Regressiva",
        "Link",
        "Data Verificação"
    ])

    personagens_ordenados = _ordenar_personagens_por_data(personagens)
    alerta_fill = PatternFill(fill_type="solid", start_color="FFF4CCCC", end_color="FFF4CCCC")
    rotten_blood_nao_fill = PatternFill(fill_type="solid", start_color="FFC6EFCE", end_color="FFC6EFCE")
    bid_baixo_fill = PatternFill(fill_type="solid", start_color="FFC6EFCE", end_color="FFC6EFCE")
    limite_alerta = datetime.now() + timedelta(days=2)

    for p in personagens_ordenados:
        ws.append([
            p[0],
            p[1],
            p[2],
            p[3],
            p[7],
            p[8],
            p[9],
            p[4],
            p[5],
            p[11],
            p[6],
            _parse_data_encerramento(p[10]) or p[10],
            "",
            p[12],
            datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        ])

        linha_atual = ws.max_row

        ws.cell(row=linha_atual, column=13).value = _formula_contagem_regressiva_excel(linha_atual)

        data_celula = ws.cell(row=linha_atual, column=12)
        if isinstance(data_celula.value, datetime):
            data_celula.number_format = "mmm d, yyyy, h:mm AM/PM"

        if str(p[4]).strip().lower() == "não":
            ws.cell(row=linha_atual, column=8).fill = rotten_blood_nao_fill

        bid_texto = str(p[6]).strip().replace(".", "").replace(",", "")
        if bid_texto.isdigit() and int(bid_texto) < 2000:
            ws.cell(row=linha_atual, column=11).fill = bid_baixo_fill

        data_encerramento = _parse_data_encerramento(p[10])
        if data_encerramento and data_encerramento <= limite_alerta:
            ws.cell(row=linha_atual, column=12).fill = alerta_fill

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sufixo_vocacao = f"_{filtro_vocacao_nome}" if filtro_vocacao_nome else ""

    nome_arquivo = (
        f"{mundo_nome}{sufixo_vocacao}_"
        f"lvl{level_minimo}_"
        f"{timestamp}.xlsx"
    ).replace(" ", "_")

    # Autoajuste de largura para todas as colunas, exceto Link (coluna 14)
    for col_idx in range(1, ws.max_column + 1):
        if col_idx == 14:
            continue

        maior = 0
        for row_idx in range(1, ws.max_row + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            valor = cell.value
            if valor is None:
                continue

            if cell.data_type == "f":
                if row_idx == 1:
                    maior = max(maior, len(str(valor)))
                continue

            maior = max(maior, len(str(valor)))

        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max(12, maior + 2)

    wb.save(nome_arquivo)
    return nome_arquivo




def verificar_outfits(driver, pesquisar_rotten_blood=False, pesquisar_soulwar=False):
    rotten_blood = "Não"
    soulwar = "Não"

    if not pesquisar_rotten_blood and not pesquisar_soulwar:
        return rotten_blood, soulwar

    try:
        botao_outfits = driver.find_element(
            By.XPATH,
            "//button[.//span[contains(normalize-space(.), 'Outfits e Montarias')]]"
        )
        botao_outfits.click()

        WebDriverWait(driver, 10).until(
            lambda d: 'outfit' in d.page_source.lower() or 'montaria' in d.page_source.lower()
        )

        pagina_lower = driver.page_source.lower()

        if pesquisar_rotten_blood and "decaying defender" in pagina_lower:
            rotten_blood = "Sim"

        if pesquisar_soulwar and ("revenant" in pagina_lower or "type=1322" in pagina_lower):
            soulwar = "Sim"
    except Exception:
        pass

    return rotten_blood, soulwar


def quest_roost_completa(driver):
    try:
        botao_quests = driver.find_element(
            By.XPATH,
            "//button[.//span[contains(normalize-space(.), 'Quests')]]"
        )
        botao_quests.click()

        campo_busca = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//input[contains(@placeholder,'Buscar quest')]"))
        )
        campo_busca.clear()
        campo_busca.send_keys("roost")
        time.sleep(0.3)

        linha_roost = driver.find_element(
            By.XPATH,
            "//tr[td[normalize-space()='The Roost of The Graveborn']]"
        )

        status_quest = linha_roost.find_element(By.XPATH, ".//td[2]//span").text.strip()
        return status_quest == "1/1"

    except Exception:
        return False


def main(
    mundo_valor="",
    mundo_nome="todos",
    vocacao_valor="",
    level_minimo="751",
    modo_rapido=False,
    progress_callback=None,
    filtro_vocacao_nome="",
    salvar_arquivo=True,
    resultados_destino=None,
    pesquisar_rotten_blood=False,
    pesquisar_soulwar=False,
):
    print("Iniciando navegador...")
    print("Desenvolvido por Guma")

    driver = None

    try:
        _emit_progress(progress_callback, stage="setup", message="Iniciando navegador...", mode="indeterminate")

        driver = iniciar_driver()
        wait = WebDriverWait(driver, 20)

        driver.get("https://rubinot.com.br/bazaar")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "select")))

        _emit_progress(progress_callback, stage="filter", message="Aplicando filtros no bazaar...", mode="indeterminate")

        selects = driver.find_elements(By.TAG_NAME, "select")

        Select(selects[0]).select_by_value(mundo_valor)
        Select(selects[2]).select_by_value(vocacao_valor)

        inputs = driver.find_elements(By.TAG_NAME, "input")
        for inp in inputs:
            placeholder = inp.get_attribute("placeholder")
            if placeholder and "nível" in placeholder.lower():
                inp.clear()
                inp.send_keys(level_minimo)
                break

        driver.find_element(By.XPATH, "//button[contains(., 'Aplicar')]").click()

        wait.until(lambda d: len(d.find_elements(
            By.XPATH,
            "//a[contains(@href,'/bazaar/')]"
        )) > 0)

        time.sleep(1)

        _emit_progress(progress_callback, stage="collect", message="Coletando links de personagens...", mode="indeterminate")

        todos_links = set()
        bid_por_link = {}

        while True:
            cards = driver.find_elements(By.XPATH, "//a[contains(@href,'/bazaar/')]")

            for c in cards:
                href = c.get_attribute("href")
                if href and re.search(r'/bazaar/\d+$', href):
                    todos_links.add(href)

                    if href not in bid_por_link:
                        bid_por_link[href] = extrair_bid_card(c)

            try:
                next_btn = driver.find_element(By.XPATH, "//button[contains(.,'>')]")

                if next_btn.is_enabled():
                    quantidade_antes = len(todos_links)
                    next_btn.click()

                    wait.until(lambda d: len(d.find_elements(
                        By.XPATH,
                        "//a[contains(@href,'/bazaar/')]"
                    )) > 0)

                    time.sleep(0.5)

                    if len(todos_links) == quantidade_antes:
                        break
                else:
                    break

            except Exception:
                break

        total_links = len(todos_links)
        print(f"Total de links coletados: {total_links}")

        _emit_progress(
            progress_callback,
            stage="process",
            message=f"Processando personagens (0/{total_links})...",
            mode="determinate",
            current=0,
            total=total_links,
            progress=0.0,
        )

        personagens = []

        for idx, link in enumerate(todos_links, start=1):
            try:
                driver.get(link)
                wait.until(EC.presence_of_element_located((By.TAG_NAME, "h2")))

                char_id = link.split("/")[-1]

                h2s = driver.find_elements(By.TAG_NAME, "h2")
                nome = h2s[1].text.strip() if len(h2s) > 1 else "Nome não encontrado"

                info = wait.until(EC.presence_of_element_located((
                    By.XPATH,
                    "//main//p[contains(., 'Mundo:')]"
                ))).text

                match_mundo = re.search(r'Mundo:\s*([^\n\r]+)', info)
                mundo_personagem = match_mundo.group(1).strip() if match_mundo else "Não encontrado"

                match_vocacao = re.search(r'Vocação:\s*([^\n\r]+)', info)
                vocacao_personagem = match_vocacao.group(1).strip() if match_vocacao else "Não encontrado"
                vocacao_personagem = limpar_vocacao(vocacao_personagem, mundo_personagem)

                match_level = re.search(r'Nível:\s*(\d+)', info)
                level = match_level.group(1) if match_level else "Não encontrado"

                pagina = driver.page_source
                match_data = re.search(
                    r'Time Left.*?([A-Z][a-z]{2} \d{1,2}, \d{4}, .*?(AM|PM))',
                    pagina
                )
                data_encerramento = match_data.group(1) if match_data else "Não encontrado"

                skill_nome = "Não encontrado"
                skill_valor = "Não encontrado"

                try:
                    driver.find_element(By.XPATH, "//button[contains(.,'Geral')]").click()

                    wait.until(EC.presence_of_element_located(
                        (By.XPATH, "//td[normalize-space()='Magic Level']")
                    ))

                    skill_nome, skill_valor = extrair_maior_skill_geral(driver)

                except Exception:
                    pass

                outfit_rotten_blood, soulwar = verificar_outfits(
                    driver,
                    pesquisar_rotten_blood=pesquisar_rotten_blood,
                    pesquisar_soulwar=pesquisar_soulwar,
                )

                roost_completa = quest_roost_completa(driver)

                driver.find_element(By.XPATH, "//button[contains(.,'Boss')]").click()

                wait.until(EC.presence_of_element_located(
                    (By.XPATH, "//input[contains(@placeholder,'boss')]")
                ))

                # Otimização: se outfit já comprova a quest/boss,
                # não precisa pesquisar esse boss na tabela.
                matou_bak = True if outfit_rotten_blood == "Sim" else boss_morto(driver, "bakragore")
                matou_mega = True if soulwar == "Sim" else boss_morto(driver, "megalomania")
                matou_bone = True if roost_completa else boss_morto(driver, "bonelord")

                # Regra de negócio: se identificou Rotten Blood,
                # considerar Bakragore como morto, mesmo se a aba Boss não refletir.
                if pesquisar_rotten_blood and outfit_rotten_blood == "Sim":
                    matou_bak = True

                # Regra de negócio: se identificou Soulwar (outfit Revenant),
                # considerar Megalomania como morto.
                if pesquisar_soulwar and soulwar == "Sim":
                    matou_mega = True

                bosses_nao_matou = []

                if not matou_bak:
                    bosses_nao_matou.append("Bakragore")
                if not matou_mega:
                    bosses_nao_matou.append("Megalomania")
                if not matou_bone:
                    bosses_nao_matou.append("Bonelord")

                boss_info = ", ".join(bosses_nao_matou) if bosses_nao_matou else "Matou todos"

                bid_valor = extrair_bid_personagem(driver)
                if bid_valor == "Não encontrado":
                    bid_valor = bid_por_link.get(link, "Não encontrado")

                personagens.append((
                    char_id,
                    nome,
                    mundo_personagem,
                    vocacao_personagem,
                    outfit_rotten_blood,
                    soulwar,
                    bid_valor,
                    level,
                    skill_valor,
                    skill_nome,
                    data_encerramento,
                    boss_info,
                    link
                ))

            except Exception:
                traceback.print_exc()

            progress = (idx / total_links) if total_links else 1.0
            _emit_progress(
                progress_callback,
                stage="process",
                message=f"Processando personagens ({idx}/{total_links})...",
                mode="determinate",
                current=idx,
                total=total_links,
                progress=progress,
            )

        print(f"Total de personagens processados: {len(personagens)}")

        if resultados_destino is not None and personagens:
            resultados_destino.extend(personagens)

        if salvar_arquivo:
            if personagens:
                _emit_progress(progress_callback, stage="export", message="Gerando planilha Excel...", mode="indeterminate")

                nome_arquivo = exportar_planilha(
                    personagens=personagens,
                    mundo_nome=mundo_nome,
                    level_minimo=level_minimo,
                    filtro_vocacao_nome=filtro_vocacao_nome,
                )
                print(f"Planilha gerada: {nome_arquivo}")

                _emit_progress(
                    progress_callback,
                    stage="done",
                    message=f"Scan finalizado com sucesso. Planilha: {nome_arquivo}",
                    mode="determinate",
                    current=1,
                    total=1,
                    progress=1.0,
                    output_file=nome_arquivo,
                )
            else:
                _emit_progress(
                    progress_callback,
                    stage="done",
                    message="Scan finalizado. Nenhum personagem encontrado.",
                    mode="determinate",
                    current=1,
                    total=1,
                    progress=1.0,
                )

        return personagens

    except Exception:
        print("ERRO GERAL:")
        traceback.print_exc()
        _emit_progress(progress_callback, stage="error", message="Erro durante execução do scan.", mode="determinate")

    finally:
        if driver:
            driver.quit()
