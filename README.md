# Scanner Rubinot (GUI + Selenium)

## Pré-requisitos

- Python 3.10+
- Google Chrome instalado

## Instalação

```bash
python -m pip install -r requirements.txt
```

## Execução local (Python)

```bash
python app_3.0.py
```

## Gerar executável `.exe`

Este projeto usa `PyInstaller` com inclusão explícita do arquivo `scanner_tibia3.0.py`.

```bash
python build_exe.py
```

Saída esperada:

- `dist/ScannerRubinot.exe` (Windows)
- `dist/ScannerRubinot` (Linux/macOS)

## Observações de empacotamento

- O `app_3.0.py` resolve automaticamente o caminho do scanner tanto em modo normal quanto em modo empacotado (`sys._MEIPASS`).
- Se o antivírus bloquear o `.exe`, adicione exceção para a pasta `dist/`.
- Em algumas máquinas o primeiro start pode demorar mais por conta do download/validação do driver do Chrome.
