import threading
from queue import Queue, Empty
from datetime import datetime

import customtkinter as ctk

import importlib.util
from pathlib import Path
import sys

def _resolver_caminho_scanner():
    if getattr(sys, "frozen", False):
        base_path = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base_path = Path(__file__).resolve().parent

    return base_path / "scanner_tibia3.0.py"


_scanner_path = _resolver_caminho_scanner()
if not _scanner_path.exists():
    raise FileNotFoundError(f"Arquivo do scanner não encontrado: {_scanner_path}")

_scanner_spec = importlib.util.spec_from_file_location("scanner_tibia3_0", _scanner_path)
scanner_tibia = importlib.util.module_from_spec(_scanner_spec)
_scanner_spec.loader.exec_module(scanner_tibia)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


mapa_mundos = {
    "(todos os Mundos)": "",
    "Auroria": "11",
    "Belaria": "15",
    "Bellum": "17",
    "Elysian": "1",
    "Lunarian": "9",
    "Mystian": "18",
    "Serenian I": "22",
    "Serenian II": "23",
    "Serenian III": "24",
    "Serenian IV": "25",
    "Solarian": "12",
    "Spectrum": "10",
    "Tenebrium": "21",
    "Vesperia": "16"
}

mapa_vocacoes = {
    "Druid": "2",
    "Sorcerer": "1",
    "Paladin": "3",
    "Knight": "4",
    "Monk": "9"
}

scan_thread = None
event_queue = Queue()
vocacao_vars = {}
var_todas_vocacoes = None
var_pesquisar_rotten_blood = None
var_pesquisar_soulwar = None
lote_atual = 0
total_lotes = 1


def _publicar_evento(payload):
    event_queue.put(payload)


def _selecoes_vocacao():
    if var_todas_vocacoes.get() == 1:
        return [("(todas as Vocações)", "")]

    selecionadas = []
    for nome, var in vocacao_vars.items():
        if var.get() == 1:
            selecionadas.append((nome, mapa_vocacoes[nome]))

    return selecionadas


def _toggle_todas_vocacoes():
    if var_todas_vocacoes.get() == 1:
        for var in vocacao_vars.values():
            var.set(0)


def _toggle_vocacao_individual():
    if any(var.get() == 1 for var in vocacao_vars.values()):
        var_todas_vocacoes.set(0)


def _executar_scan_worker(mundo_nome, vocacoes_selecionadas, level, pesquisar_rotten_blood, pesquisar_soulwar):
    try:
        print("====================================")
        print("Scanner Rubinot Pro")
        print("Desenvolvido por twitch.tv/tvguma")
        print("Data:", datetime.now())
        print("====================================")

        print("Mundo selecionado:", mundo_nome)
        print("Vocações selecionadas:", [v[0] for v in vocacoes_selecionadas])
        print("Level:", level)
        print("Pesquisar Rotten Blood:", pesquisar_rotten_blood)
        print("Pesquisar Soulwar:", pesquisar_soulwar)

        mundo_valor = mapa_mundos.get(mundo_nome)

        if mundo_valor is None:
            raise Exception("Mundo inválido")

        if not vocacoes_selecionadas:
            raise Exception("Selecione ao menos uma vocação")

        if not str(level).isdigit() or int(level) <= 0:
            raise Exception("Informe um level mínimo válido (número inteiro positivo)")

        total_scans = len(vocacoes_selecionadas)
        resultados_consolidados = []

        for indice, (vocacao_nome, vocacao_valor) in enumerate(vocacoes_selecionadas, start=1):
            event_queue.put({
                "stage": "scan_batch",
                "mode": "determinate",
                "batch_index": indice,
                "batch_total": total_scans,
                "message": f"Executando varredura {indice}/{total_scans} - Vocação: {vocacao_nome}"
            })

            scanner_tibia.main(
                mundo_valor=mundo_valor,
                mundo_nome=mundo_nome if mundo_nome != "(todos os Mundos)" else "todos",
                vocacao_valor=vocacao_valor,
                level_minimo=level,
                modo_rapido=False,
                progress_callback=_publicar_evento,
                filtro_vocacao_nome=("todas" if vocacao_nome == "(todas as Vocações)" else vocacao_nome.lower()),
                salvar_arquivo=False,
                resultados_destino=resultados_consolidados,
                pesquisar_rotten_blood=pesquisar_rotten_blood,
                pesquisar_soulwar=pesquisar_soulwar,
            )

        if resultados_consolidados:
            _publicar_evento({"stage": "export", "mode": "indeterminate", "message": "Gerando planilha consolidada..."})

            sufixo_vocacoes = ""
            if total_scans > 1 and vocacoes_selecionadas[0][0] != "(todas as Vocações)":
                nomes = [nome.lower() for nome, _ in vocacoes_selecionadas]
                sufixo_vocacoes = "-".join(nomes)

            nome_arquivo = scanner_tibia.exportar_planilha(
                personagens=resultados_consolidados,
                mundo_nome=mundo_nome if mundo_nome != "(todos os Mundos)" else "todos",
                level_minimo=level,
                filtro_vocacao_nome=sufixo_vocacoes,
            )

            _publicar_evento({
                "stage": "done",
                "mode": "determinate",
                "message": f"Scan finalizado com sucesso. Planilha: {nome_arquivo}",
                "progress": 1.0,
                "output_file": nome_arquivo,
            })
        else:
            _publicar_evento({
                "stage": "done",
                "mode": "determinate",
                "message": "Scan finalizado. Nenhum personagem encontrado.",
                "progress": 1.0,
            })

    except Exception as e:
        print("ERRO NA INTERFACE:")
        print(e)
        event_queue.put({"stage": "error", "message": f"Erro: {e}"})

    finally:
        event_queue.put({"stage": "thread_finished"})


def executar_scan():
    global scan_thread, lote_atual, total_lotes

    if scan_thread and scan_thread.is_alive():
        return

    mundo_nome = campo_mundo.get()
    level = campo_level.get().strip()
    vocacoes_selecionadas = _selecoes_vocacao()
    pesquisar_rotten_blood = (var_pesquisar_rotten_blood.get() == 1)
    pesquisar_soulwar = (var_pesquisar_soulwar.get() == 1)

    if not vocacoes_selecionadas:
        status_label.configure(text="Selecione ao menos uma vocação ou '(todas as Vocações)'.")
        return

    lote_atual = 0
    total_lotes = max(1, len(vocacoes_selecionadas))

    botao.configure(state="disabled")
    progresso.set(0)
    barra_progresso.configure(mode="indeterminate")
    barra_progresso.start()
    status_label.configure(text="Iniciando scan...")

    scan_thread = threading.Thread(
        target=_executar_scan_worker,
        args=(mundo_nome, vocacoes_selecionadas, level, pesquisar_rotten_blood, pesquisar_soulwar),
        daemon=True,
    )
    scan_thread.start()


def processar_eventos():
    global lote_atual, total_lotes
    try:
        while True:
            evento = event_queue.get_nowait()
            stage = evento.get("stage")
            mode = evento.get("mode")
            message = evento.get("message", "")

            if stage == "scan_batch":
                lote_atual = evento.get("batch_index", lote_atual)
                total_lotes = max(1, evento.get("batch_total", total_lotes))
                progresso_base = (lote_atual - 1) / total_lotes
                barra_progresso.stop()
                barra_progresso.configure(mode="determinate")
                progresso.set(progresso_base)
            elif mode == "indeterminate":
                barra_progresso.configure(mode="indeterminate")
                barra_progresso.start()
            elif mode == "determinate":
                barra_progresso.stop()
                barra_progresso.configure(mode="determinate")
                if stage == "process" and total_lotes > 0 and lote_atual > 0:
                    progresso_lote = float(evento.get("progress", 0))
                    progresso_geral = ((lote_atual - 1) + progresso_lote) / total_lotes
                    progresso.set(progresso_geral)
                else:
                    progresso.set(evento.get("progress", 0))

            if message:
                status_label.configure(text=message)

            if stage in {"done", "error", "thread_finished"}:
                if stage in {"done", "error"}:
                    barra_progresso.stop()
                    barra_progresso.configure(mode="determinate")
                    if stage == "done":
                        progresso.set(1)

                if stage == "thread_finished":
                    botao.configure(state="normal")

    except Empty:
        pass

    janela.after(150, processar_eventos)


janela = ctk.CTk()
janela.title("Scanner Rubinot Pro")
janela.geometry("520x640")

ctk.CTkLabel(
    janela,
    text="Scanner Rubinot Pro",
    font=("Arial", 24, "bold")
).pack(pady=(20, 5))

ctk.CTkLabel(
    janela,
    text="Desenvolvido por twitch.tv/tvguma",
    font=("Arial", 14)
).pack(pady=(0, 15))

frame = ctk.CTkFrame(janela)
frame.pack(pady=10, padx=20, fill="both", expand=True)

ctk.CTkLabel(frame, text="Mundo:").pack(pady=(15, 0))
campo_mundo = ctk.CTkOptionMenu(frame, values=list(mapa_mundos.keys()))
campo_mundo.set("(todos os Mundos)")
campo_mundo.pack(pady=5)

ctk.CTkLabel(frame, text="Level mínimo:").pack(pady=(15, 0))
campo_level = ctk.CTkEntry(frame)
campo_level.insert(0, "751")
campo_level.pack(pady=5)

ctk.CTkLabel(frame, text="Vocações (selecione uma ou mais):").pack(pady=(15, 5))

var_todas_vocacoes = ctk.IntVar(value=1)
check_todas_vocacoes = ctk.CTkCheckBox(
    frame,
    text="(todas as Vocações)",
    variable=var_todas_vocacoes,
    command=_toggle_todas_vocacoes
)
check_todas_vocacoes.pack(pady=2)

for nome_vocacao in mapa_vocacoes.keys():
    var_vocacao = ctk.IntVar(value=0)
    vocacao_vars[nome_vocacao] = var_vocacao

    ctk.CTkCheckBox(
        frame,
        text=nome_vocacao,
        variable=var_vocacao,
        command=_toggle_vocacao_individual
    ).pack(pady=2)

var_pesquisar_rotten_blood = ctk.IntVar(value=0)
ctk.CTkCheckBox(
    frame,
    text="Pesquisar Rotten Blood",
    variable=var_pesquisar_rotten_blood,
).pack(pady=(10, 4))

var_pesquisar_soulwar = ctk.IntVar(value=0)
ctk.CTkCheckBox(
    frame,
    text="Pesquisar Soulwar",
    variable=var_pesquisar_soulwar,
).pack(pady=(2, 8))

botao = ctk.CTkButton(
    frame,
    text="Iniciar Scan",
    command=executar_scan,
    height=45
)
botao.pack(pady=20)

progresso = ctk.DoubleVar(value=0)
barra_progresso = ctk.CTkProgressBar(frame, variable=progresso, mode="determinate", width=380)
barra_progresso.set(0)
barra_progresso.pack(pady=(5, 10))

status_label = ctk.CTkLabel(frame, text="")
status_label.pack(pady=10)

ctk.CTkLabel(
    janela,
    text="© 2026 twitch.tv/tvguma - Todos os direitos reservados",
    font=("Arial", 10)
).pack(pady=(10, 15))

janela.after(150, processar_eventos)
janela.mainloop()
