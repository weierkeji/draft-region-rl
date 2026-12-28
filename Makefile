.PHONY: default clean

default: main.pdf

# Both entry points use the modular manuscript and the same figure sources.
FIGURES := $(wildcard figures/*.png figures/motivation/pdf/*.pdf \
            prime-rl-methods/prime-rl-r3-figures/pdf/*.pdf) \
            prime-rl-methods/prime-rl-r3-figures/overview/prime-rl-overview.pdf
paper.pdf: paper.tex
main.pdf paper.pdf: main.tex $(wildcard tex/*/*.tex) $(FIGURES) \
                     reference.bib background.bib acmart.cls ACM-Reference-Format-citation-order.bst
	latexmk -pdf $(@:.pdf=.tex)

clean:
	latexmk -C main.tex paper.tex
