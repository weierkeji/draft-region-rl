.PHONY: default clean

default: main.pdf

main.pdf: main.tex $(wildcard tex/*/*.tex prime-rl-methods/prime-rl-r3-figures/pdf/*.pdf) prime-rl-methods/prime-rl-r3-figures/overview/prime-rl-overview.pdf background.bib
paper.pdf: paper.tex prime-rl-methods/prime-rl-r3-figures/prime-rl-methods.pdf

main.pdf paper.pdf: reference.bib acmart.cls ACM-Reference-Format-citation-order.bst $(wildcard figures/*)
	latexmk -pdf $(@:.pdf=.tex)

clean:
	latexmk -C main.tex paper.tex
