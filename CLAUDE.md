# carsex

Bot para o servidor de Cobblemon "Planeta Cobblemon" (Minecraft 1.21.1 Fabric, perfil do
Modrinth). Coleta os ovos de 4 pastures lado a lado, vende Magikarps no `/sts` a cada 2:05
e, depois de cada venda, traz Magikarps das caixas escolhidas do PC (de começo, Box 1 a 3)
para o time. Roda também nas
máquinas dos amigos do dono (outras telas, outros launchers), como exe. Até 14/12/2026 se
chamava "Bot das pastures", o nome que esta pasta mantém. O código está no GitHub
(https://github.com/SamuelcCouto/botmine, público), e os amigos baixam o `carsex.zip` das
releases: veja "Versões e GitHub".

Tudo do projeto fica nesta pasta: código, testes, imagens, registros e anotações. Como o
jogo se comporta, coordenadas e o que já foi testado: `FLUXO.md`.

## Regras combinadas com o dono
- Não criar, alterar nem apagar nada na pasta do jogo ou do perfil do Modrinth: o servidor
  não permite manipular arquivos do jogo. Ler o `options.txt` (F3+P, escala da interface
  e FOV) pode.
- Venda não tem volta. Vender só Magikarp e nunca: o slot 1 (Litwick, que faz os ovos
  chocarem 2x mais rápido), shiny, HA (habilidade oculta: a linha "HA: Sim" da dica,
  pedida pelo dono na v5) ou Pokémon cuja dica não deu para ler (o HA também). IVs 100%, só
  com a opção "Vender também os Magikarps 100%" marcada no painel (começa desmarcada;
  pedida pelo dono na v4).
- O bot fala com o jogo só por mensagens de janela (PostMessage) e lê a imagem por
  PrintWindow. Não usa o mouse nem o teclado de verdade: o dono usa o PC ao mesmo tempo.
- Com o jogador no Minecraft, o bot espera. A exceção é a opção "/sts enquanto você
  joga" (começa desmarcada; pedida pelo dono na v5.1, que esquecia o `/sts` explorando):
  na hora da venda, numa pausa dele (1,5 s sem tecla nem botão do mouse), com a mira à
  vista e sem chat aberto, o bot abre o `/sts`, vende e traz outro Magikarp pelo `/pc`.
  SÓ COM VIP (pedido do dono na v5.4: sem o `/pc`, explorando, não há de onde trazer
  Magikarps; sem VIP, a opção e o Modo exploração ficam apagados). O aviso na tela é
  também para ele vender à mão: o bot percebe a venda dele (a confirmação do `/sts`
  aberta sem o bot e depois fechada), segue o ritmo a partir dela e traz outro pelo
  `/pc` numa pausa dele; se ele não vender, o bot vende. Sem Magikarp no time nem nas
  caixas, aguarda novos (confere a cada 5 min). Nada de `/carteira`, `/uar tempo`,
  coleta, andar ou `/home` com ele jogando, e o bot só
  fecha os menus que ele mesmo abriu (nunca a pausa ou um menu do jogador). SÓ
  MAGIKARP: os Pokémon da exploração nunca são vendidos (as regras de venda são as de
  sempre, e o `/sts` que não abre por uma tecla dele não conta para parar o bot).
- Nada que disfarce o bot de jogador humano.
- Reinício do servidor: o `/uar tempo` responde no chat "Tempo até o próximo restart:
  6h 2min 28s" (verde) e "Tempo desde o último restart: 1h 25min 49s" (amarelo). O
  bot o manda a cada 30 min (a cada 5 min a menos de 30 min do reinício) e anota em
  `reinicios.csv` as leituras, o `/sts` desativado e a ida ao spawn. O dono quer saber
  se o reinício segue um padrão (pedido na v5.4): deixar anotando alguns dias.
- Avisos são notificações do Windows (o ícone perto do relógio), nunca bipes. Clicada,
  a notificação abre o painel na aba dela. Resumo da sessão ao pausar (com a hora em
  que volta e o que fará) e ao desligar.
- Os que ficam no time (100% com a opção desmarcada, shiny, HA): com o time cheio deles,
  o bot os leva para a caixa de guardar escolhida no painel e traz outros (pedido do
  dono na v5; até a v4.5, tirá-los era só à mão, "pra não ficar anti jogo"). Sem caixa
  de guardar, ficam no time e o dono os tira à mão. Só move do time para a caixa de
  guardar, Magikarp lido por inteiro; nunca solta (Release) nem leva para outro lugar.
- O rendimento é medido pela carteira: o primeiro comando de cada ligada é o
  `/carteira` (o servidor responde no chat "Moedas: 2.798.178,2"); o bot escreve "Você
  começou a executar com X na carteira" e confere de novo a cada 5 min.
- Ritmo do `/sts`: clicar no Pokémon 2:05 depois do V anterior (os 2 min do servidor mais
  5 s de folga).
- Sem ver as pastures (o servidor manda todos para o spawn), o bot usa `/home breed`: a
  home que o dono marcou de frente para as pastures. Fora delas (não vê os 4 ninhos em
  duas olhadas, 11 s uma da outra), ele só vende e, depois de cada venda ou tentativa no
  `/sts`, usa o `/home breed` (o primeiro na hora; no máximo 1 a cada 90 s), até voltar
  a ver as pastures, e nunca para por isso: "vender e tentar voltar, sem spammar" (o
  dono, na v4.5). Depois de reiniciar, o servidor demora um tempo indefinido para o
  `/home` funcionar (responde "Teleportando..." e não teleporta).
- Os nomes das homes mudam no painel (Configurações > Homes): a de frente para as
  pastures ("breed") e a de frente para o PC ("pc"). Cada jogador marca as suas (o dono
  ensina "/home breed" e "/home pc"; alguém pode usar "/home fazenda").
- Perto de reiniciar, o servidor desativa o `/sts` ("O comando /sts está desativado no
  momento.") e depois manda todos para o spawn. Isso não é falha: o bot segue coletando
  os ovos, tenta o `/sts` de novo a cada 3 min e, de volta do spawn pelo `/home breed`,
  na hora.
- O bot só mexe nas caixas do PC escolhidas no painel (Configurações > Nomear boxes,
  das 50 do servidor): as de pegar (de começo, Box 1 a 3; passa para a seguinte quando
  uma acaba) e a de guardar (de começo, nenhuma; nunca é de pegar). O nome de cada uma
  vai no painel, para quem renomeou as caixas; vazio, o de fábrica ("Box 7"; com o jogo
  em português, "Pasta 7", e o painel do time, "Equipe": o bot conhece os dois
  idiomas). Sem achar uma delas em 53 passadas de caixa, desliga avisando que a
  configuração das boxes está incorreta.
- A chave "VIP" do painel (começa ligada; o dono tem VIP) separa o que é de VIP e de
  jogador casual, para features futuras. Ligada, o PC abre primeiro pelo `/pc` (que no
  servidor é do VIP) e, só se ele não abrir, por um bloco de PC colado nas pastures, na
  fileira delas: à direita da 4ª e/ou à esquerda da 1ª. Desligada, o bot nem tenta o
  `/pc` e vai direto ao bloco. Clique direito no bloco abre a mesma tela do `/pc`.
- "Só vender" sem VIP: o jogador fica parado de frente para um PC, e o bot abre o PC
  com o botão direito, sem andar. Marcar essa combinação no painel mostra um aviso disso
  (Cancelar desfaz). Se esse PC não abrir (o servidor mandou para o spawn), o bot usa o
  `/home pc`, que o deixa de frente para o PC (o primeiro na hora; no máximo 1 a cada
  90 s; não depois de você jogar há menos de 5 min), e tenta de novo. O dono pediu clique
  esquerdo no PC; o bot usa o direito, que é o que abre o PC (o esquerdo bate no bloco).
- O painel tem um modo só para o dono testar, que é segredo: não o citar no CHANGELOG,
  no README, no LEIA-ME, nas notas das releases nem em nada que os jogadores leiam.

## Como usar
- Dois cliques em `carsex.pyw` ou no atalho "Abrir carsex", na área de trabalho, abrem o
  painel. Em cima, sempre à vista: a situação, Ligar, Desligar, Pausar (15 min; também
  Ctrl+Alt+P, de qualquer lugar) e o botão do tema (claro ou escuro). Com uma versão
  nova no GitHub, uma faixa com "Atualizar agora" (no exe: baixa o `carsex_novo.exe`,
  desliga, e o exe novo, aberto com `--instalar`, espera o antigo fechar, se copia por
  cima e abre ligado se estava; pelo código, "Baixar" abre a página). Fechar a janela
  também desliga; minimizar
  leva para a bandeja do Windows (um clique no ícone abre; o botão direito tem Pausar,
  Modo exploração e Desligar). Avisos para o jogador são notificações do Windows saindo
  desse ícone, nunca bipes (o dono não gosta: v5.3): o bot parou, o time cheio dos que
  ficam e, só no "Só vender", os Magikarps acabando (menos de 30 min de vendas). Três abas (o dono pediu pouco texto):
  - Rendimento: em destaque, quanto a carteira subiu desde que ligou (sem leitura da
    carteira, a soma das vendas), com a hora da última leitura ao lado; a contagem até
    a próxima venda, grande; pelas vendas, a última hora e a média por minuto; numa
    linha, os ovos e o aproveitamento (vendas feitas / possíveis, 1 a cada 2:05); e
    os Magikarps que restam nas caixas de pegar (contados ao abrir o PC) e até quando
    dão.
    Desligado, mostra a última vez ligado (de `sessoes.csv`).
  - Configurações: valem na hora, com o bot ligado, e ficam em `preferencias.json`.
    "Voltar a agir depois que você sai do jogo" (Instantâneo, 10 s, 15 s, 30 s, 1 min;
    sem escolher, 1 min): o tempo sem você no jogo (e depois de Ligar) até o bot mexer
    nele. A chave "VIP" e, na linha dela, "Modo exploração" (liga "Só vender" e "/sts
    enquanto você joga" num clique, guardando como estavam; de novo, volta; mexer numa
    das duas à mão acaba o modo). "Só vender, sem coletar os ovos": não coleta, não anda, não usa
    o `/home breed`; vende e traz das Box 1 a 3 pelo `/pc` ou, sem VIP, pelo PC da
    frente (e o `/home pc`). "Vender também os Magikarps 100%". "/sts enquanto você
    joga": vende com o jogador no jogo, só com VIP (veja as regras). "Abrir com o
    Windows" (o valor "carsex" em HKCU\...\Run, com `--minimizado`): perto do relógio,
    sem ligar; ao abrir o Minecraft, com o bot desligado e o painel escondido, a
    notificação "Vai breedar hoje?". Homes: os nomes da de
    frente para as pastures e da de frente para o PC. "Nomear boxes", que abre a janela
    das 50 caixas: nome no jogo, pegar e guardar. "Testar configuração": confere o
    jogo, F3+P, a tela, o chat, as pastures, o `/sts` e o PC com as caixas, sem vender
    nem usar o `/home`. E "Salvar gravação", que guarda o que houve nos últimos
    minutos.
  - Registro: só o que o bot escreve.
- `pythonw carsex.pyw --ligar` abre o painel já ligado (para religar sem clicar; o
  `--so-vendendo` das versões antigas é aceito e não faz nada). Com `--minimizado`, ele
  abre minimizado e devolve o foco a quem o tinha: use sempre ao religar com o dono no
  PC (o Tk ignora o "minimizado e sem foco" do STARTUPINFO e do `start /min`). Fechar o
  painel (WM_CLOSE) desliga com segurança.
- Pelo terminal: `python coletor.py --vender` (sem `--vender`, só mostra o que venderia).
  Ctrl+C no meio de uma venda pode vender sem registrar: o painel não tem esse problema.
- Para compartilhar: `python gerar_exe.py` gera o exe (PyInstaller, um arquivo só, sem
  precisar de Python), confere-o escondido (`--verificar`: desenha o painel numa área de
  trabalho invisível, sem tirar o foco) e refaz `carsex.zip`: a pasta "carsex" com o
  `carsex.exe` e o `LEIA-ME.txt` (abrir, preparar o jogo, usar). O exe leva só o
  código, `ascii.png`, `ascii_original.png`, `ref_*.png`, `unifont_latin.txt` e `bot.ico`: nada de vendas,
  registro, depuração, gravação, amostras, testes, `CLAUDE.md` ou `FLUXO.md`. Refazer o
  zip quando o código ou o LEIA-ME mudarem. O exe guarda os dados na pasta dele e recusa
  abrir de dentro do zip.

## Versões e GitHub
- Repositório público: https://github.com/SamuelcCouto/botmine (branch `main`). Os amigos
  baixam o bot das releases: o `carsex.zip` na primeira vez e, para atualizar, só o
  `carsex.exe` (o `gerar_exe.py` deixa os dois na pasta). Os links "versão mais nova" do
  README e do LEIA-ME só funcionam se os arquivos da release se chamarem sempre assim.
- Nunca vão para o git (estão no `.gitignore`): `vendas.csv`, `reinicios.csv`, `sessoes.csv`,
  `registro*.txt`, `preferencias.json`, `gravacao/`, `depuracao/`, `testes/saida/`, o exe
  e o zip. Amostra nova, só com o minimapa (coordenadas, bioma e nomes), o chat de outros
  jogadores, as plaquinhas de nome e a barra de tarefas tapados; as originais ficam em
  `amostras_originais/`, também fora do git.
- Cada leva de mudanças que vai para os amigos é uma versão: subir `VERSAO` em
  `lugares.py` (o painel a mostra), anotar no `CHANGELOG.md`, rodar os testes e o
  `gerar_exe.py`, fazer commit e push e publicar a release:
  `gh release create vN carsex.zip carsex.exe --title "carsex vN" --notes "..."` (a tag
  é a versão).
- Os commits usam o e-mail noreply do GitHub do dono (configurado só neste repositório),
  para o e-mail dele não ficar público.

## Arquivos
- `carsex.pyw`: os dois cliques que abrem o painel.
- `README.md`: a página do GitHub (baixar, atualizar, desenvolver, publicar uma versão).
  `CHANGELOG.md`: o que mudou em cada versão.
- `painel.py`: a janela (abas, temas, a chave VIP, as homes) e os
  indicadores. `coletor.py`: o laço (o /carteira, coleta, a olhada a cada 5 s, venda,
  PC; o PC ao lado das pastures; fora delas, o `/home breed` depois de cada venda; só
  vendendo sem VIP, o PC da frente e o `/home pc`). `carteira.py`: o /carteira
  (manda e lê as moedas no chat). `reinicio.py`: o `/uar tempo` e o `reinicios.csv`
  (os reinícios anotados e o intervalo entre eles). `vendedor.py`: venda no /sts e as contas (vendas.csv, sessoes.csv).
  `regras.py`: o que pode ser vendido e por que um Magikarp fica. `pc.py`: das caixas de
  pegar para o time e do time para a de guardar (acha as caixas pelo nome). `lugares.py`: onde ficam os dados (a pasta do bot ou do exe), os recursos
  (dentro do exe) e a versão (`VERSAO`). `gerar_exe.py`: o exe e o zip.
  `visao.py`: ninhos, ovos e menus na imagem. `leitor.py`: lê a dica do /sts e as mensagens
  do chat (em qualquer tamanho do texto do chat; também um valor depois de um rótulo,
  como as moedas) com as fontes que o bot conhece.
  `bandeja.py`: o ícone perto do relógio, o atalho Ctrl+Alt+P, o aviso na tela antes
  do `/sts` (com o jogador jogando) e a conferência de versão nova no GitHub (só lê a
  página pública); só o painel de verdade os cria, não os testes.
  `fundo.py`: teclas e cliques para a janela. `captura.py`: imagem da janela. `tela.py`:
  converte as posições, medidas na tela de referência (a do dono), para a tela atual; na
  de referência, devolve exatamente as medidas originais. `gravador.py`: a caixa-preta.
- `ascii.png` e `ascii_original.png`: as fontes do jogo que o bot conhece: a do jogo do
  dono (de um pacote de recursos) e a original do Minecraft. Numa terceira fonte, o bot
  não lê a dica, e não vende.
- `vendas.csv`: todas as vendas (quando, slot, ivs, preço). Dá o total "desde sempre" e a
  hora da última venda, que segura a próxima. Não apagar nem editar com o bot ligado.
- `sessoes.csv`: uma linha por vez que o bot ficou ligado (início, fim, vendas, moedas,
  ovos e, desde a v4, a carteira na primeira e na última leitura), escrita ao desligar.
  Dá o rendimento da última vez ligado, que o painel mostra desligado. As linhas de antes da v4 não têm a carteira: o
  bot lê as colunas pela posição.
- `preferencias.json`: o que se escolhe no painel e fica para a próxima vez (as
  Configurações e o tema). Sem ele: 1 min, VIP ligado, opções desmarcadas, homes
  "breed" e "pc", pega das Box 1 a 3 sem caixa de guardar, tema claro.
- `registro.txt`: tudo o que o painel mostrou (passou de 1 MB, vira `registro_antigo.txt`).
- `gravacao/`: a caixa-preta. `eventos.txt` (cada tecla, clique, imagem e o que foi
  reconhecido, com milésimos), `fotos/` (uma por minuto, 3 h) e `paradas/` (uma pasta por
  parada: resumo, eventos de 30 min, imagens dos últimos minutos uma a uma). Quando o
  dono disser que o bot parou, começar pela pasta mais nova de `paradas/`.
- `depuracao/`: imagens de quando algo não foi reconhecido.
- `unifont_latin.txt`: as letras latinas da fonte do PC (a Unifont, dos arquivos do
  Minecraft): o bot desenha com elas o nome de cada caixa para achá-la pelo título.
- `ref_*.png`: textos do /pc usados como referência (`ref_box1` a `ref_box3`, os títulos
  das caixas, só nos testes), tirados do jogo em inglês; `ref_*_pt.png`: os mesmos em português,
  desenhados com a fonte do PC (veja "O PC em português" no `FLUXO.md`). `amostra_*.png` e `testes\amostras`: imagens do jogo para testar a visão.
  `bot.ico`: o ícone do ovo.

## Testes
Na pasta do bot:
- `python testes\teste_vendedor.py`: casos raros da venda (inclusive o `/sts` desativado
  pelo servidor, com a imagem de verdade), o HA, quais ficam no time, a opção de vender
  os 100% e o `sessoes.csv` antigo e novo, com um jogo de mentira.
- `python testes\teste_painel.py`: o painel com o bot de verdade e um jogo de mentira (abre
  a janela por uns 20 s; com `--escondido`, roda sem mostrar a janela, para não tirar o
  foco de quem está usando o PC), inclusive o `/carteira` como primeiro comando (com a
  resposta de verdade), a contagem da próxima venda e o `/sts` desativado, o tempo
  para voltar a agir, "só vender", "vender os 100%" e a chave VIP trocados com o bot
  ligado, o "/sts enquanto você joga" marcado e desmarcado, o Pausar, o aviso do "só vender" sem
  VIP (confirmado e cancelado), os nomes das homes, "Nomear boxes" (o
  que a janela recusa e o que vale no bot ligado) e o tema escuro.
- `python testes\teste_telas.py`: outras telas e escalas de interface, com imagens do jogo
  redesenhadas (também a caixa pelo título e os espaços vazios do PC), a dica com o HA, e a mensagem do `/sts` desativado no chat, desenhada como o jogo desenha
  (em cada tela e tamanho do texto do chat), nas duas fontes; as mensagens laranja do
  servidor no chat cheio (não são ninhos); imagens de uma outra máquina de verdade
  (`outra_maquina_*.png`), do spawn (`spawn_*.png`: nenhuma fileira) e das pastures na
  luz laranja do fim de tarde (`pastures_luz_laranja.png`: os ovos); a resposta do
  `/carteira` (a de verdade, `carteira_chat.png`, e desenhada em cada tela, tamanho do
  chat e fonte).
- `python testes\teste_pausa.py`: menu de pausa e telas fora do jogo (desenhadas, nas
  duas fontes, e uma real), `limpar_tela` (e a tela que o Esc não fecha, como o jogo
  carregando), fora das pastures (o `/home breed` na hora e depois de cada venda, sem
  spammar, e o servidor que demora a teleportar depois de reiniciar), o ninho vazio de
  perto, a caixa-preta e o laço (o `/carteira` primeiro, o "só vender" e a olhada a
  cada 5 s), com um jogo de mentira; e o "/sts enquanto você joga": só numa pausa sua,
  sem menu nem chat aberto (o chat desenhado é reconhecido e nenhuma imagem real é
  confundida), com VIP o `/pc`, sem VIP a espera por novos Magikarps, o `/sts` que não
  abre sem contar para parar e o `limpar_tela` que não aperta Esc fora dos menus do bot;
  o aviso na tela antes do `/sts`, a pausa e o "Testar configuração"; a sua venda à mão
  (a confirmação do `/sts` de verdade), só com VIP, a limpeza das imagens velhas e o
  `/uar tempo` (num `reinicios.csv` de teste).
- `python testes\teste_bandeja.py`: as versões, o "Atualizar agora" (de um servidor de
  mentira nesta máquina: o exe inteiro, o que não é programa, a troca com `--instalar`)
  e o aviso na tela, que não se mexe à toa; a notificação clicada e o abrir com o
  Windows (numa chave de teste do registro).
- `python testes\teste_pc.py`: a busca das caixas (fora de ordem, faltando, 53
  passadas, o PC aberto na última caixa, a Box 48 dando a volta, caixas com nome e o
  título "Magikarp 100" de um print do jogo), guardar os que ficam (a caixa cheia, o
  Magikarp que não vai), o time cheio dos que ficam, o reabastecer (e a espera do slot vendido
  aparecer vazio), o `/pc` e o PC ao lado das pastures (e o "só vender", que não anda;
  e sem VIP: o PC da frente e o `/home pc`, sem encher o chat), o PC em português
  (`pc_*_pt.png`), os nomes das homes, o ninho da mira (também de perto, agachado, em imagens de verdade:
  `mira_agachado_*.png`), os Magikarps contados na caixa (imagens de verdade) e as
  contas do painel, com um PC de mentira.
- `python testes\teste_painel_jogo.py`: no jogo de verdade, e vende de verdade. Só com o
  dono de acordo.

Fotos e registros dos testes ficam em `testes\saida`.

## Ambiente
- Python 3.14 (`%LOCALAPPDATA%\Programs\Python\Python314`) com Pillow. O
  atalho abre o `pythonw.exe` de lá. PyInstaller instalado para o usuário (`pip --user`),
  só para o `gerar_exe.py`. Git e o `gh` (logado na conta do dono) para o GitHub.
- Minecraft maximizado num monitor 1920x1080 (área do jogo 1920x1009), interface
  automática (4), FOV 110, F3+P. É a tela de referência: o bot também funciona em outras
  (`tela.py`; veja "Outras telas" no `FLUXO.md`).
- A pasta fica no OneDrive: quando ele segura o `vendas.csv` por um instante, o bot
  insiste por alguns segundos em vez de parar.
