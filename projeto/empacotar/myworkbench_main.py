"""Ponto de entrada do executável: o mesmo `myworkbench` da linha de comando (sem comando, abre a janela)."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from myworkbench.cli import main
    main()
