# carsex

Bot para o servidor **Planeta Cobblemon** (Minecraft 1.21.1 com Cobblemon). Coleta os ovos
de 4 pastures lado a lado, vende Magikarps no `/sts` a cada 2:05 e, depois de cada venda,
traz Magikarps das Box 1 a 3 do PC para o time. Roda em segundo plano: manda as teclas e
os cliques direto para a janela do jogo, sem usar o seu mouse nem o seu teclado.

## Baixar

**[carsex.zip, a versão mais nova](https://github.com/SamuelcCouto/botmine/releases/latest/download/carsex.zip)**
([todas as versões](https://github.com/SamuelcCouto/botmine/releases))

1. Extraia o zip (botão direito > Extrair tudo) e abra o `carsex.exe` da pasta `carsex`.
2. Leia o `LEIA-ME.txt` que vem junto: como preparar o jogo, como usar e o que fazer se
   algo não funcionar.

Só funciona no Windows. Não precisa instalar nada.

## Atualizar

**[carsex.exe, a versão mais nova](https://github.com/SamuelcCouto/botmine/releases/latest/download/carsex.exe)**

A versão que você tem aparece no painel, na primeira linha do registro (por exemplo,
"carsex v3"). Quando sair uma nova, o painel avisa numa faixa no alto, com o botão
"Atualizar agora": ele baixa a versão nova, troca o `carsex.exe` e abre de novo. Para
atualizar à mão:

1. Feche o painel do carsex.
2. Baixe só o `carsex.exe` pelo link acima e troque o da sua pasta por ele.
3. Abra de novo. As vendas, o registro e as suas escolhas no painel continuam: ficam nos
   outros arquivos da pasta.

O que mudou em cada versão: [CHANGELOG.md](CHANGELOG.md).

## O que ele nunca vende

O Pokémon do slot 1 do time, shiny e qualquer Pokémon cuja dica ele não consiga ler.
Magikarp com IVs 100%, só se você marcar "Vender também os Magikarps 100%" nas
Configurações do painel. Venda não tem volta.

## Vender enquanto você joga

Só com VIP. Marque "/sts enquanto você joga" nas Configurações: o bot vende no `/sts`
a cada 2:05 mesmo com você no jogo, numa pausa sua (sem tecla nem clique), sem menu nem
chat aberto, e traz outro Magikarp pelo `/pc`. Se você vender à mão quando o aviso
aparecer, o bot percebe e segue a partir da sua venda. Só Magikarp: os Pokémon que
você pega explorando nunca são vendidos.

Para sair explorando, o botão **Modo exploração** (Configurações, ou o menu do ícone perto
do relógio) liga "Só vender" e "/sts enquanto você joga" num clique; de novo, volta como
estava.

Para uma pausa, aperte **Pausar** no painel ou **Ctrl+Alt+P** (funciona até de dentro do
jogo): o bot fica parado 15 min. Com "/sts enquanto você joga", um aviso aparece no alto
do jogo 5 s antes de cada /sts.

## Notificações, reinício e abrir com o Windows

O bot avisa por notificações do Windows: quando para, quando o time enche, quando
pausa e quando desliga (com o resumo da sessão). Clicada, a notificação abre o painel.
Com "Abrir com o Windows" marcado, o carsex abre perto do relógio, sem ligar, e lembra
você com "Vai breedar hoje?" quando o Minecraft abre. O bot confere com o `/uar tempo`
quando o servidor reinicia e anota cada reinício em `reinicios.csv`.

## Antes de ligar

**Testar configuração**, nas Configurações, confere o jogo, o `/sts` e o PC com as suas
caixas, sem vender nada. Minimizado, o painel fica na bandeja do Windows, perto do
relógio.

## Sem VIP

O bot abre o PC com o `/pc`, que no servidor é do VIP. Sem VIP, desligue a chave "VIP"
nas Configurações do painel e coloque um bloco de PC colado nas pastures, como explica o
`LEIA-ME.txt`. Com "Só vender" e sem VIP, deixe o personagem parado de frente para um PC
e marque ali a home `pc` (`/sethome pc`): o bot volta para lá se o servidor mandar todo
mundo para o spawn. Os nomes das homes mudam nas Configurações, e as caixas do PC, em
"Nomear boxes".

## Para quem mexe no código

- Windows com Python 3.14 e Pillow (`pip install pillow`). O PyInstaller só é preciso
  para gerar o exe.
- `pythonw carsex.pyw` abre o painel direto do código.
- [CLAUDE.md](CLAUDE.md): as regras combinadas e o mapa dos arquivos.
  [FLUXO.md](FLUXO.md): como o jogo se comporta, as medidas da tela e o que já foi
  testado.
- Testes, na pasta do bot, com um jogo de mentira: `python testes\teste_vendedor.py`,
  `python testes\teste_pausa.py`, `python testes\teste_pc.py`,
  `python testes\teste_telas.py` e `python testes\teste_painel.py --escondido`. O
  `testes\teste_painel_jogo.py` roda no jogo de verdade e vende de verdade.
- O que fica só na sua máquina (está no `.gitignore`): vendas, sessões, registro,
  preferências, gravação e depuração. As imagens de teste vão com o minimapa (as
  coordenadas), o chat de outros jogadores e a barra de tarefas tapados.

### Publicar uma versão

1. Suba `VERSAO` em `lugares.py` e anote as mudanças no [CHANGELOG.md](CHANGELOG.md).
2. Rode os testes e `python gerar_exe.py`: ele gera o exe, confere-o escondido e refaz o
   `carsex.zip`.
3. Faça o commit e o push, e publique a release com o zip e o exe (os nomes
   `carsex.zip` e `carsex.exe` não mudam, para os links "versão mais nova" continuarem
   valendo):

   ```
   gh release create v4 carsex.zip carsex.exe --title "carsex v4" --notes "o que mudou"
   ```

## Créditos

`ascii_original.png` é a fonte do Minecraft (Mojang) e `ascii.png` a de um pacote de
recursos: o bot as usa só para reconhecer os textos do jogo. Minecraft, Cobblemon e o
Planeta Cobblemon pertencem aos seus donos; este projeto não tem ligação com eles.
