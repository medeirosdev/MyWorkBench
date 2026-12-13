"""Ponto de entrada do executável: o mesmo `forja` da linha de comando (sem comando, abre a janela)."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from forja.cli import main
    main()
