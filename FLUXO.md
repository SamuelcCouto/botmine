# Fluxo observado no jogo (Minecraft 1.21.1, Cobblemon, 09 a 12/12/2026)

## Coleta
- Os pais ficam na pasture; o jogador coloca manualmente.
- Segurar a picareta (slot 1). Botão direito no ninho com ovo manda o ovo para a hotbar.
- Ninho sem ovo: o clique abre o menu da pasture, que fecha com ESC.
- O ovo choca no inventário e o Pokémon vai para a party. Com a party cheia, vai para o
  PC, no primeiro espaço livre da Box 1 ("Your party was full! Magikarp has been added
  to your PC."). O /sts só vende da party: o bot traz da Box 1 depois de cada venda.
- O bot acha os ninhos pela cor da palha e os ovos pelo claro e azulado (visao.py).
  Com a luz das lanternas da sala, a palha fica laranja e sem azul (amostra_lanterna.png).
- Os ninhos precisam formar uma reta. Com a câmera de lado, uma lanterna parecia ninho
  (amostra_camera_torta.png); agora isso é recusado e o bot avisa.

## Segundo plano (fundo.py e captura.py)
- Teclas e cliques vão por mensagens para a janela do jogo (PostMessage): o mouse e o
  teclado de verdade e o foco não mudam. A imagem vem da própria janela (PrintWindow),
  mesmo atrás de outras janelas ou no segundo monitor. Minimizado não funciona.
- Precisa de F3+P (pauseOnLostFocus:false), senão o jogo pausa fora de foco.
- Fora de foco o jogo ignora o movimento do mouse: a câmera não gira. O bot anda de lado
  agachado (Shift + A/D) até a mira ficar no ninho. Agachado, a cena sobe uns 47 px.
- Menu aberto = a mira (cruz no centro, cores invertidas) não aparece. O chat aberto
  também cobre a mira. Muitas mensagens novas no chat podem cobrir a mira por até 10 s.
- Se o jogador entra no Minecraft, o bot espera; mexer o mouse no jogo gira a câmera, e
  o personagem precisa voltar a ficar de frente para as pastures.
- Blocos no caminho impedem o bot de chegar na pasture da ponta.

## Regras de venda (código em `regras.py`)
- Vender somente Magikarp.
- Nunca vender o slot 1: é o Litwick, que faz os ovos chocarem 2x mais rápido.
- Nunca vender Magikarp com IVs 100%.
- Nunca vender shiny.

## Venda (/sts)
- `T`, `/sts`, Enter. O menu mostra os Pokémon da party na ordem dela (3 posições à
  esquerda do botão de informação, 3 à direita).
- Passar o mouse mostra: espécie, level, shiny, lendário, ultra beast, paradox, HA,
  habilidade, IVs, gênero, forma, pokébola e preço (definido pelo servidor).
- Pokémon com held item não pode ser vendido.
- Preço (informado pelo jogador): depende de quantos IVs estão em 31, não da porcentagem.
  Visto: 83 e 84% = 8517; 84, 85, 88, 97 e 98% = 10017.
- Guardar entre os Magikarps: somente 100% (todos em 31) e shiny.
- Uma vez, um único clique no slot 2 (mesma posição do V) vendeu sem parar na confirmação.
  Causa desconhecida.
- Venda antes dos 2 min: o chat mostra "Você deve esperar".
- Perto de reiniciar, o servidor desativa o /sts: veja "/sts desativado antes de
  reiniciar", no fim.
- O /sts confere os 2 min no clique no Pokémon, contados da venda anterior. Clicado 1 s
  antes, a confirmação não abriu e o chat logo mostrou "Pronto para vender no STS". A
  tentativa cedo não aumentou a espera: 1 min depois vendeu normalmente.
- Ritmo do bot: clica no Pokémon 2:05 depois do V anterior (2 min + 5 s de folga). Ele
  abre o /sts 10 s antes, escolhe o Magikarp e espera a hora do clique; o V vem ~2 s
  depois. Abrir o /sts só na hora e então escolher dava 2:11 entre as vendas.
  A hora da última venda vem do vendas.csv, então reiniciar o bot não adianta a venda.
- Venda recusada (confirmação que não abre ou V sem efeito, por exemplo depois de uma
  venda feita à mão): tenta de novo 2:05 depois; para após 3 recusas seguidas.
- Logo depois de uma venda, um ovo pode chocar direto no slot que ficou vazio; aí o /pc
  não tem o que trazer.
- Time só com 100%, shiny ou não reconhecidos: o bot avisa (notificação; até a v5.2, um bipe) e segue
  coletando. Pelo jeito, 5 IVs vêm dos pais em 31 e 1 é sorteado (todos os vendidos
  tinham de 83 a 98%): cerca de 1 em 32 sai 100%.
- Clicar num Pokémon abre a confirmação: V (confirmar) à esquerda, no lugar da 2ª posição;
  X à direita; o Pokémon escolhido no meio, com a mesma dica de dados.
- Depois de confirmar, o chat mostra "Vendido o Magikarp por total de ..." e o menu volta
  para a lista, com "Slot vazio" na posição vendida.
- Coordenadas na tela de referência (janela maximizada num monitor 1920x1080, área
  1920x1009, interface automática = 4; em outra tela, veja "Outras telas"): party em
  x = 744, 815, 886, 1031, 1102, 1174 e y = 344; confirmar em (815, 344); Pokémon
  escolhido em (959, 353); mira em (958, 506).

## Painel (`painel.py`, aberto por `carsex.pyw` ou pelo atalho)
- Janela com Ligar e Desligar; fechar a janela também desliga. Só abre um painel por vez.
- Desligar nunca para entre o clique no Pokémon e o registro da venda. Nos outros passos
  para em ~1 s (testado no meio de uma coleta, andando agachado), solta o Shift e fecha
  o /sts se ele ficou aberto.
- Mostra o que o bot está fazendo, as vendas desde que ligou, o total desde sempre, a
  hora da próxima venda e o registro. O registro também vai para registro.txt (passou de
  1 MB, vira registro_antigo.txt).
- Ctrl+C no terminal no meio de uma venda pode vender sem registrar: em 12/12, por volta
  das 06:35, o slot 2 sumiu sem linha no vendas.csv, e o /sts recusou a venda seguinte.

## PC (/pc, código em `pc.py`)
- `T`, `/pc`, Enter. Abre na última caixa vista; a seta da esquerda fica em (742, 174)
  e a da direita em (1156, 174).
- Box 1: 6 colunas x 5 linhas, centros em (678 + 108c, 298 + 108r).
- Party à direita: slot 1 (1421, 288), 2 (1545, 319), 3 (1421, 410), 4 (1545, 441),
  5 (1421, 533), 6 (1545, 565). Slot vazio é só cinza.
- Passar o mouse mostra à esquerda: nome, natureza, habilidade e golpes. Não mostra IVs:
  um Magikarp 100% trazido para o time fica nele, porque o /sts não o vende.
- Os textos usam outra fonte, branca (252, 252, 252). O bot compara com imagens de
  referência: ref_party.png, ref_box1.png, ref_magikarp.png e ref_release.png.
- Ícone do Magikarp: ~92 pixels vermelhos e ~2 dourados. Shiny é dourado: fica na caixa.
- Shift + clique esquerdo num Pokémon da caixa manda ele para um slot vazio do time, e
  vice-versa. Funciona em segundo plano. Com o time cheio, o shift + clique só "pega" o
  Pokémon no cursor e aparece o botão Release; outro clique no mesmo espaço devolve.

## Outras telas (`tela.py`, 12/12/2026)
- As coordenadas deste arquivo são da tela de referência: área 1920x1009, interface 4,
  FOV 110. O `tela.py` as converte para a tela atual do jeito que o Minecraft desenha:
  - interface: a escala é calculada como o jogo calcula (a automática ou a escolhida em
    GUI Scale); a grade de "pixels de interface" é a área dividida pela escala,
    arredondando para cima; cada menu fica no centro dela (o /sts tem 176x168 pixels de
    interface, o /pc 349x205).
  - mundo: o tamanho das coisas na tela acompanha a altura da área e o FOV; o bot analisa
    a imagem nessa proporção, e as medidas dos ninhos e ovos continuam as mesmas.
- A escala da interface e o FOV vêm do options.txt (só leitura): o do perfil "Planeta
  Cobblemon" do Modrinth; sem ele, o de um perfil com "cobblemon" no nome (Modrinth,
  CurseForge ou Prism) ou o do .minecraft. Sem nenhum: interface automática, FOV 110 e
  F3+P considerado feito (o painel avisa).
- Na tela de referência, o código novo leu exatamente o mesmo que o antigo em 43 imagens
  do jogo (posições, dicas, textos e espaços do /pc, ninhos e ovos).
- Dica do /sts: cada pixel da fonte tem `escala` pixels da tela. O itálico inclina 1 pixel
  a cada 4 de altura, em qualquer escala. Numa tela estreita a dica pode sair à esquerda
  do cursor: o bot recorta os dois lados.
- Textos do /pc: cada pixel da fonte tem meio pixel de interface. Em escala ímpar, alguns
  pixels da tela caem na divisa entre dois da fonte e não contam.
- O bot recusa, com aviso, a escala de interface 1 (janela pequena demais ou escolhida
  assim) e o /pc que não cabe na tela.
- Num monitor com escala do Windows diferente da do principal, o Windows mostraria a
  janela com outro tamanho: o bot mede e copia a janela em pixels reais.
- Testado com imagens do jogo redesenhadas (`testes\teste_telas.py`): menus em 12 telas,
  de 700x505 a 4K, letras da dica nas escalas de 2 a 8 e ninhos nas telas que não são
  mais largas que a de referência (uma tela proporcionalmente mais larga, como 1366x768
  ou 1280x720, mostra dos lados o que as imagens não têm). No jogo de verdade em outra
  tela: veja "Outra máquina", no fim.
- O ninho embaixo da mira fica com a contagem de ovo no limite em qualquer tela: a cruz
  corta a palha e o bot ignora a área da mira, que cobre o ovo.

## Só vendendo, sem as pastures (12/12/2026)
- O servidor manda todos para o spawn de tempos em tempos. Com a opção marcada no painel,
  depois de 3 rodadas sem ver as 4 pastures o bot para de coletar (andar e clicar no
  spawn poderia mexer em outra coisa) e segue vendendo no /sts, com as mesmas regras.
- Só vendendo, ele repõe o time com Magikarps das Box 1, 2 e 3 (Box 1 primeiro; passa
  para a seguinte pela seta da direita e confere que o título mudou).
- Volta a coletar só ao desligar e ligar de novo, com o personagem nas pastures.
- Testado com um jogo de mentira; ainda não no jogo.
- (14/12: mudou; veja "O /home que demora depois de reiniciar".)

## Achar o jogo em outro launcher (12/12/2026)
- Um launcher próprio do Cobblemon deu outro título à janela, e o bot (que procurava
  "Minecraft..." no título) não achava o jogo. Agora ele procura janelas do tipo GLFW30,
  que todo Minecraft 1.21 usa: primeiro título "Minecraft...", depois as do Java, depois
  qualquer outra desse tipo.
- A pasta do jogo vem do `--gameDir` da linha de comando do jogo aberto (só leitura): é
  de lá que ele lê o options.txt, qualquer que seja o launcher.
- `py fundo.py` mostra a janela achada, a pasta e o tamanho da tela (diagnóstico).
- 12/12/2026, no jogo: o servidor mandou para o spawn, mas o bot seguiu vendo 4 pastures
  (sem ovos) por uma hora e só olhou a Box 1; quando ela acabou, ficou indo ao /sts e ao
  /pc sem nada. Agora, com a opção marcada, o /pc sempre busca nas Box 1 a 3 (a 2 e a 3
  só quando a 1 acaba), e avisa uma vez quando as três acabam.

## Menu de pausa que volta (13/12/2026)
- O bot parava com "um menu não fecha": o menu de pausa abria de novo logo depois de cada
  Esc. O options.txt diz pauseOnLostFocus:false (o jogo guarda o F3+P), então apertar
  F3+P ao abrir o jogo, como o painel pedia, LIGA a pausa só na memória do jogo, e o bot
  não tem como ler isso. O painel, o LEIA-ME e a mensagem de parada agora explicam:
  F3+P até o chat mostrar "Pause on lost focus: disabled".

## O bot pausava o próprio jogo (13/12/2026)
- Correção do diagnóstico anterior: não era o F3+P. O `limpar_tela` só via "sem menu"
  pela mira, e a mira é desenhada com as cores invertidas do fundo: em pedra cinza média
  (a sala das pastures) ela some. Sem mira, o bot apertava Esc, que abria a pausa; o Esc
  seguinte fechava; e assim até desistir com "um menu não fecha".
- Agora (`visao.qual_tela`) o bot reconhece o menu de pausa pelo texto branco "Back to
  Game" no meio da tela, com a fonte do jogo, na grade da interface (1 pixel por pixel da
  interface). Testado no menu de pausa de verdade (`testes/amostras/pausa_real.png`).
  Também reconhece "Back to Server List" (desconectado), "Respawn" (morte) e
  "Multiplayer"/"Join Server" (fora do servidor): param o bot com o motivo.
- `limpar_tela`: pausa aberta → Esc e confere que fechou (e que não voltou em 0,7 s; se
  voltar 3 vezes, é a pausa ao perder o foco: para e explica o F3+P). Sem pausa e sem
  mira → Esc; se abriu a pausa, não havia menu: outro Esc e pronto.
- Imagem de uma cor só (tela bloqueada, protetor de tela) → o bot espera e confere de
  novo a cada 15 s, sem apertar nada.

## /home breed (13/12/2026)
- O dono marcou a home "breed" de frente para as pastures. Sem ver as 4 pastures (depois
  de esperar 11 s pelo chat), o bot usa `/home breed` e espera até 20 s pelos ninhos.
  3 rodadas seguidas sem sucesso: com a opção marcada, só vende e tenta o /home a cada
  10 min (voltando a coletar quando vê as pastures); sem a opção, para.
- Em 12/12 o bot "via" 4 pastures sem ovo por mais de uma hora enquanto o dono estava no
  spawn. Os ovos aparecem a cada 2 min (mediana), 99% em menos de 11 min: 20 min sem ovo
  também dispara o /home breed (no máximo a cada 20 min).
- (14/12: as 3 tentativas viraram insistência; veja "O /home que demora depois de
  reiniciar".)

## Caixa-preta (13/12/2026)
- `gravador.py`: eventos com milésimos (teclas, cliques, imagens, mira, telas, ninhos,
  estado do Windows: quem está em foco, tempo sem mexer no PC, tela bloqueada), uma foto
  por minuto e, a cada parada, uma pasta em `gravacao/paradas` com as imagens dos últimos
  10 minutos (o nome de cada uma traz o passo anterior a ela).
- No jogo (13/12, 19:03): a mira sumiu no cinza (contraste 36), o Esc abriu a pausa, o bot
  a reconheceu e fechou: o caso que antes travava passou sem parar.
- Folga do /home (`CORTESIA`, 5 min): você jogou, virou o personagem e trocou de janela;
  o bot foi usar o /home breed e só não teleportou porque você voltou ao jogo. Agora, até
  5 min depois da última vez com o Minecraft em foco, ele não usa o /home (nem conta para
  parar): só vende. Passados os 5 min fora do jogo, usa o /home normalmente.
- Religar com o dono por perto: com o Start-Process normal, o painel novo tomou o foco do
  jogo por 6 s. Abrir com `--minimizado` (veja "Código novo no jogo de verdade"): o
  STARTUPINFO minimizado e sem foco, que o `start /min` também usa, o Tk ignora.

## Jogando junto com o bot (13/12/2026, 19:05 a 19:30)
- O seu mouse, passando por cima da janela do jogo (mesmo sem o foco), leva o cursor
  do jogo junto: às 19:05:56 a dica do slot 3 sumiu ("não reconhecido"). Uma dica lida
  com o cursor fora do lugar pode ser de outro slot; a confirmação do /sts pega isso,
  menos se o primeiro clique vender direto (já aconteceu). Agora:
  - `fundo.seu_mouse()` lê onde está o mouse e se está em cima do jogo (GetCursorPos,
    WindowFromPoint; só leitura). Parado, mesmo em cima do jogo, ele não move nada.
  - `vendedor.dica_em` confere o mouse a cada 0,1 s durante a leitura: se ele mexeu em
    cima do jogo, lê de novo; depois de 5 vezes, desiste (Indisponivel).
  - `fundo.clicar_esquerdo` espera o mouse parar ou sair de cima do jogo (até 10 s; senão
    desiste sem clicar) e manda o cursor de novo colado ao clique.
- Interrompido logo depois do V (você abriu o jogo): a venda é registrada mesmo sem
  conferir o slot vazio (a confirmação mostrava o mesmo Magikarp).
- Das 19:19 às 19:22, cada olhada rápida do dono em outra janela (2 a 6 s) fazia o bot
  apertar Esc (fechando um menu dele) e abrir o /sts; ao Desligar, o bot ainda apertou
  Esc 3 vezes no jogo. O dono desligou o bot. Agora:
  - `RESPIRO` (1 min): depois de ver você no jogo, o bot só mexe nele com 1 min sem
    você lá. (14/12: o tempo passou a ser escolhido no painel.)
  - `soltar_tudo` solta só as teclas que o bot apertou (antes soltava Shift, A e D
    sempre, também no meio do seu jogo); ao ligar, solta as três só se você não
    estiver no jogo.
  - Desligar parado (esperando) não toca no jogo; no meio de uma ação, fecha o menu.
- A folga do /home (5 min) também vale logo depois de ligar.
- `teste_painel.py --escondido`: o painel novo, aberto pelo Start-Process, tirou o foco
  do jogo às 19:05:51 (o Windows deixou, mesmo com a trava de foco no máximo).

## Ligado pelo painel antigo (13/12/2026, 21:50)
- Às 21:49:59 o dono clicou em Ligar no painel aberto desde as 19:05: rodou o código de
  antes das correções. A caixa-preta dizia "versão 037d0825" (a nova) porque
  `gravador.versao()` lia os arquivos da pasta na hora de ligar, não o código carregado.
  A pista foi o "solta shift/a/d" ao ser interrompido (o código novo só solta o que
  apertou). Agora `gravador.CARREGADA` guarda a versão de quando o bot abriu;
  `qual_versao()` mostra também a da pasta quando ela mudou, e o bot avisa ao ligar
  ("feche o bot e abra de novo"). O resumo das paradas usa a mesma informação.
- No mesmo Ligar, o bot escreveu /sts e Enter 1 s depois do clique, e o dono voltou ao
  jogo 3 s depois: encontrou o /sts aberto. Agora o `RESPIRO` (1 min) vale também ao
  ligar ("acabei de ligar: começo a mexer no Minecraft depois de 1 min sem você lá").
  `teste_painel.py` encurta o respiro para 4 s e confere que, logo depois de Ligar, o bot
  não aperta nada.

## Box 1 a 3, PC ao lado das pastures, rendimento e exe (13/12/2026, 22:00 a 23:00)
- Caixas: o título ("Box 1") usa a fonte do PC, com traço de 2 px (cada pixel da fonte é
  2x2 na tela de referência), na região de `ref_box1`. `ref_box2` e `ref_box3` saíram de
  capturas reais. O PC abre na última caixa vista (no teste, a Box 3). `pc.ir_para`
  passa pelas setas: sabendo o número, vai direto; com outro nome, vai para a esquerda;
  passando do ponto (caixas fora de ordem) ou sem o título mudar 2 vezes (a ponta de um
  PC que não dá a volta), varre num sentido só. No máximo 53 passadas; sem achar, para
  (`fundo.Parada`) com o aviso da configuração das boxes. Na 1ª abertura de cada ligada,
  confere as 3 antes de mexer em qualquer Pokémon.
- O dono pôs um PC colado à esquerda da pasture 1 e outro à direita da pasture 4. Da home
  (bem perto: ninhos a uns 194 px um do outro, contra 170 na referência), com a mira no
  4º ninho os 4 aparecem (`testes\amostras\pc_ao_lado.png`), mas na frente do PC da
  direita o 1º ninho fica embaixo do painel do time; com a mira no 1º ninho, a mão
  (picareta) cobre o 4º. Por isso o bot não se guia pelos ninhos na frente do PC: alinha
  com o ninho da ponta e anda 1 bloco sem olhar. Agachado, o Minecraft anda 1,295 bloco
  por segundo (0,3 da velocidade de 4,317), o que bate com o `PIXELS_POR_SEGUNDO` = 220
  medido a 170 px por bloco: `UM_BLOCO` = 1/1,3 s.
- Com a mão cobrindo o 4º ninho, a coleta no 1º saía como "o ovo continua lá" (o bot
  exigia ver os 4 depois do clique), com o ovo já no inventário
  (`testes\amostras\ninho_na_mira_mao.png`). Agora a conferência usa só o ninho da mira
  (`visao.ninho_na_mira`: mancha de palha do tamanho de um ninho, a até 60 px da mira). E,
  terminando num ninho da ponta sem ver os 4, o bot anda 1 bloco para o meio.
- Às 22:37 o dono entrou no jogo por 9 s e a câmera ficou de lado para as pastures: de
  pé o bot ainda via os 4 ninhos, agachado não (a câmera baixa e a perspectiva muda), e
  as tentativas de alinhar falharam ('vi 0') até as 22:41, quando ele voltou ao jogo por
  2 s e desvirou a câmera. Agora, sem ver os 4 ninhos agachado, o bot desiste dos outros
  ninhos da rodada e, na 2ª rodada assim (com 5 min sem o dono no jogo), usa o /home
  breed, que desvira a câmera.
- O painel mostra o rendimento com `vendedor.Contas` (lê o vendas.csv só no que entrou
  desde a última vez) e `sessoes.csv`. A janela cresce com a escala do Windows.
- Para ver o painel sem tirar o foco de quem usa o PC: `CreateDesktop` + `SetThreadDesktop`
  antes de criar a janela; ela é desenhada numa área de trabalho invisível e o
  PrintWindow funciona lá. Mostrar a janela normal (mesmo fora da tela, com
  WS_EX_NOACTIVATE) tirava o foco. O `--verificar` do painel usa isso para conferir o exe.
- Exe: PyInstaller 6.22 (um arquivo só, 31 MB, com Tk e Pillow). Dados ao lado do exe
  (`lugares.DADOS`), recursos dentro dele (`lugares.RECURSOS` = `sys._MEIPASS`), versão em
  `versao.txt` gerado na hora. Aberto de dentro do zip (o Windows o copia para uma pasta
  temporária), ele avisa para extrair e fecha.

## Código novo no jogo de verdade (13/12/2026, desde 22:57)
- O dono fechou o painel antigo às 22:56:54 e ligou o novo às 22:57:08. A `sessoes.csv`
  começou com a vez do painel antigo (21:49:59 a 22:56:54: 31 vendas, 310.527, 34 ovos),
  tirada do registro e do vendas.csv.
- 1º PC da ligada (/pc, 22:58:22): abriu na Box 1; 2 cliques na seta da direita até a
  Box 3 ("conferi as caixas: Box 1, Box 2 e Box 3 estão no PC") e 2 na da esquerda de
  volta à Box 1, em 6 s.
- No mesmo PC, o shift+clique pegou o Magikarp em vez de mandá-lo para o time ("release"
  na tela): o bot o devolveu à caixa e trouxe 0. Já tinha acontecido 2 vezes em 12/12
  (16:05 e 17:06), também logo depois de abrir o /pc e sem trocar de caixa, contra
  centenas de vezes certas. O PC seguinte (23:00:30) trouxe 1. Não achei a causa.
- Depois de uma venda sem reposição, a venda seguinte foi de novo no slot 4 (22:55, 22:58
  e 23:00): o time parece subir para fechar o buraco, ou um ovo chocou no lugar vago.
- PC ao lado das pastures, no jogo (23:09, teste com o /pc desligado): na frente do 4º
  ninho (já alinhado), Shift + D por 0,77 s, clique direito: o PC da direita abriu em
  1,7 s. Conferiu as Box 1 a 3, trouxe 1 Magikarp, Esc, Shift + A por 0,77 s de volta: dali
  via os 4 ninhos (o 4º a 12 px da mira), sem precisar do passo para o meio. 17 s do
  "abrindo o PC" até voltar a coletar.
- O painel reaberto depois do teste (Popen com STARTUPINFO SW_SHOWMINNOACTIVE) apareceu
  normal, sem minimizar, e tomou o foco do app do Claude em 1 s, com a trava de foco do
  Windows no máximo (ForegroundLockTimeout 2147483647): o Tk não usa o STARTUPINFO e o
  Windows deixou. Agora o painel tem `--minimizado`: `iconify()` antes de aparecer e, se
  mesmo assim ele tomar o foco, devolve para a janela de antes (quem está em foco pode
  passá-lo adiante), conferindo a cada 30 ms nos 2 primeiros segundos. Com
  `--minimizado` ele também não traz para a frente um painel que já estava aberto.
- Teste do `--minimizado` (23:17, uma janela do Tk com o mesmo `painel._abrir_minimizado`,
  aberta como o trocar_painel.py abre o painel): mesmo minimizada, a janela tomou o foco
  ao aparecer (0,7 s depois de lançada; o Tk a ativa). Conferindo aos 0,3 s, ficou com o
  foco ~300 ms; a cada 30 ms, ~20 ms (1 de 65 conferências). Nos dois, minimizada e com o
  foco de volta na janela de antes.

## /sts desativado antes de reiniciar (14/12/2026)
- 00:47:02 a 00:48:05: o /sts não abriu 5 vezes seguidas (uma a cada 16 s) e o bot parou
  às 00:48:11. Nas imagens da parada, o chat diz "O comando /sts está desativado no
  momento.". Segundo o dono, o servidor desativa o /sts um pouco antes de reiniciar
  (quando manda todos para o spawn), para ninguém vender no instante do teleporte.
- A mensagem: texto branco (251, 251, 251) com sombra (62, 62, 62), na linha mais nova
  do chat, logo acima da barra de vida: y 825 a 847 e x 13 a 775 na tela de referência.
  O chat do dono tem o texto em 81,87% (chatScale 0.8186619718309859 no options.txt):
  cada pixel de fonte vale 4 x 0,8187 = 3,27 pixels da tela, com traços de 3 e 4 pixels.
  A comparação exata com a fonte ampliada (`leitor._achar`, escala inteira) não serve.
- Como o jogo desenha o chat (conferido pixel a pixel com a imagem de verdade). Em pixels
  de fonte do chat (pixels de interface divididos pelo chatScale), a base da linha mais
  nova fica em floor((altura da grade - 40) / chatScale). Cada linha tem 9 de altura, com
  o texto 1 abaixo do topo da linha e 4 à direita da borda. Um pixel da tela é pintado
  se o centro dele cai num pixel da letra.
- `leitor.no_chat` lê o chat pixel de fonte a pixel de fonte, no meio de cada um,
  tentando a grade a cada 1/3 de pixel de fonte (na horizontal e na vertical). Compara
  com a fonte na escala 1, exato.
  - Procura "O comando /sts est" e "desativado no momento" (o "á" não está nas fontes
    que o bot conhece). Os dois podem estar em linhas diferentes: o chat estreito quebra
    a mensagem.
  - Funciona com 1,5 pixel da tela por pixel de fonte ou mais: interface 2 com o chat
    em 75% ou mais, ou interface 3 ou mais com o chat a partir de 50%.
  - Leva 0,1 s na imagem de verdade e uns 2 s com o mundo branco atrás do chat. Só roda
    quando o /sts não abre.
- O bot, quando o /sts não abriu e o chat tem a mensagem:
  - não conta falha;
  - não aperta Esc: o chat já fechou, e o Esc abriria a pausa;
  - tenta de novo em 3 min e, nesse tempo, segue coletando os ovos (só vendendo, só
    espera);
  - de volta do spawn pelo /home breed (o servidor reiniciou), tenta o /sts na hora;
  - no painel, "O servidor desativou o /sts às ..." fica no lugar da contagem.
  Sem a mensagem, o /sts que não abre continua parando o bot na 5ª vez seguida.
- Ao ligar, o bot avisa se não consegue ler o chat: escondido (chatVisibility 2),
  opacidade abaixo de 100% (o texto deixa de ser branco puro) ou texto pequeno demais.
- O dono religou às 01:01:31, ainda com o código de antes. O bot vendeu às 01:04 e 01:06
  normalmente.

## Outra máquina: a letra do jogo e a barra de itens (14/12/2026)
- Primeiro teste em outra máquina (19:22 a 19:30): área 1920x1051, interface 2, FOV 110,
  jogo em português, outro launcher. O /sts abriu nas 3 vezes, os pontos dos slots
  bateram e o bot coletou 4 ovos, mas não vendeu: os 5 slots saíam "não reconhecido". As
  duas dicas que ficaram em tamanho real são de Magikarps vendáveis (97% e 82%, 8517).
- A letra: a fonte do jogo muda com o pacote de recursos. A do dono (`ascii.png`) não é a
  original; a da outra máquina é. Mudam 19 das letras que o bot usa (em "Magikarp", o M e
  o g), os algarismos 1, 2, 5 e 7 e o %. A comparação é exata, então nada batia.
  - `leitor.FONTES` tem as duas. A da dica é aquela em que "Magikarp" bate, e o resto da
    dica é lido com ela; o chat e as telas fora do jogo são procurados nas duas.
  - `ascii_original.png` é o `assets/minecraft/textures/font/ascii.png` do Minecraft
    1.21.1 (só lido do arquivo do jogo, nada foi mudado lá).
- A barra de itens: com a interface em 2 e o chão atrás, os espaços vazios dela ficam cor
  de palha ((52, 50, 25)), com uns 40 pontos cada. Quatro deles formam uma fileira mais
  regular que a dos ninhos, e `achar_ninhos` devolvia a barra (y 1031) no lugar dos
  ninhos (y 620): o bot andava para o lado errado, e a distância até a mira ficava em 38
  px sem mudar ("não consegui ficar na frente dela"). Agora o que tem o centro na barra
  (182x22 pixels de interface, no meio da base da tela) não conta. Nas 602 imagens
  gravadas na máquina do dono, nenhuma fileira certa mudou.
- "o ovo continua lá" na 1ª rodada de lá: a mira estava na madeira, acima dos ninhos. O
  bot só anda para os lados; a altura da câmera é a que o jogador deixou (ou a da home).
- O PC em português: nos textos do Cobblemon 1.8.1, "Party" vira "Equipe", "Box 1" vira
  "Pasta 1" e "Release" vira "Soltar". O bot só conhece os em inglês (o LEIA-ME pede o
  jogo em inglês): num jogo em português ele vende o que está no time, mas não reconhece
  o PC. Não aconteceu na gravação (sem venda, ele não chegou a abrir o PC).
  - Dá para gerar as referências sem print: os textos do PC são a fonte unifont do
    Minecraft em negrito, com meio pixel de interface por pixel de fonte. Cada letra é
    desenhada duas vezes, a segunda 1 pixel de fonte à direita, e avança largura // 2 + 1
    pixels de interface, mais meio (o espaço: 4 + 1). Os 6 textos das `ref_*.png`
    desenhados assim saíram idênticos às capturas.

## O /home que demora depois de reiniciar, os ovos na luz laranja e o PC (14/12/2026, noite)
- O nome: o bot passou a se chamar carsex (painel, `carsex.pyw`, `carsex.exe`,
  `carsex.zip`, atalho "Abrir carsex"). A pasta continua "Bot das pastures". O painel
  novo e o antigo usam a mesma trava (`Local\BotDasPastures`): com o antigo aberto, o
  novo avisa para fechá-lo.
- O /home que demora: o servidor reiniciou por volta das 20:15 e, por um tempo
  indefinido, o `/home breed` respondia "Teleportando para a home breed..." (laranja) e
  não teleportava. O bot tentou 3 vezes e ficou preso no spawn (só vendendo, com o /home
  a cada 10 min). Agora, longe das pastures:
  - insiste no /home: a cada 10 s (`INSISTIR`) nas primeiras 20 tentativas, depois a cada
    2 min (`INSISTIR_DEPOIS`); espera os 11 s do chat só na primeira;
  - segue vendendo; o PC, só pelo `/pc` (e o `/pc` que não abre não conta para desistir
    dele: o servidor pode estar reiniciando);
  - sem a caixa "seguir só vendendo", para depois de 50 tentativas (`DESISTIR`: só as
    pausas somam 63 min); com ela, não para nunca;
  - de volta ("de volta: vejo as 4 pastures"), vende na hora se o /sts estava desativado
    ou sem abrir.
  - (19/12, v4.5: a insistência e a parada depois de 1 hora saíram; agora é um /home
    depois de cada venda, sem parar. Veja "A coleta de perto, a olhada a cada 5 s, o
    spawn e a chave VIP".)
  - Uma tela que o Esc não fecha (o mundo carregando depois do teleporte): espera 15 s e
    tenta de novo (`fundo.TELA_PRESA`); só para ("um menu não fecha") depois de 5 min.
  - O /sts que já abriu nesta ligada e para de abrir: é o servidor que não responde.
    Depois da 5ª falha, tenta a cada 3 min e só para na 25ª. Se nunca abriu, para na 5ª.
- No spawn, a visão via "4 ninhos" (gravação das 20:17 a 20:19): armaduras douradas de
  outros jogadores e a barra de fome, numa diagonal (`spawn_armaduras.png`), e uma linha
  laranja do servidor no chat (`spawn_chat_do_servidor.png`). Agora o ninho precisa:
  - ter o centro perto da altura da mira (até 1/4 da altura da imagem) e no máximo 2,5
    vezes mais largo que alto (`NINHO_COMPRIDO`), escolhido entre as 8 maiores manchas;
  - formar fileira quase deitada (inclinação até 0,5: `FILEIRA_INCLINADA`), com o vão
    médio até 2,5 vezes o ninho mais largo (`VAO_LARGO`), e fora do rodapé (a barra de
    itens com a vida e a fome: 182x49 pixels de interface);
  - estar no mesmo lugar (30 px) em duas imagens com 0,5 s de diferença: gente andando e
    o chat rolando mudam de lugar ("4 coisas cor de palha, mas não paradas").
  As mensagens laranja e amarelas desenhadas como o jogo (9 telas, 2 fontes, 1 e 10
  linhas) não formam fileira; nas pastures, o chat laranja por cima de um ninho pode
  dar um ovo falso nele (o clique só abre o menu da pasture, que o bot fecha).
- Os ovos na luz laranja do fim de tarde (20:20 a 20:22, `pastures_luz_laranja.png`): os
  ovos ficam menos azuis, e a regra fixa não os via. Agora o ovo é comparado com a palha
  do próprio ninho: mais de 1,3 vez o brilho dela e azul pelo menos 0,2 acima do dela (em
  proporção ao canal mais forte), em 4 pontos ou mais (`PONTOS_DE_OVO`). Nas 1039 imagens
  gravadas: 22 com ovos que antes passavam e agora são vistos, nenhuma fileira certa
  perdida e 61 fileiras falsas a menos (spawn, salas de madeira).
- O PC que abria sem trazer nada (20:28, 20:38 e 21:00): o dono tinha deixado o PC na
  caixa "breed", a 50ª (a última). Num título que não é Box 1 a 3, o bot ia para a
  esquerda: 49 passadas (uns 40 s com o PC aberto) até a Box 1; às 21:00 o dono voltou
  ao jogo no meio. O PC dá a volta (da última caixa, a seta da direita vai à Box 1).
  Agora, numa caixa de outro nome, o bot tenta primeiro a direita, até 3 vezes (`SONDAR`),
  e depois segue para a esquerda: da "breed", 1 passada; pior caso no PC do dono, 52.
  O título para ver se a caixa mudou (`_titulo`) é lido entre as setas (x 790 a 1110),
  inteiro mesmo nos nomes compridos.
- E às 20:56:31: o PC abriu 3 a 4 s depois da venda do slot 4, e o time no PC ainda
  mostrava o slot ocupado ("trouxe 0"). Agora o /sts anota os slots que viu vazios ou
  vendeu (`Vendedor.vagas`) e o PC espera até 6 s (`ESPERAR_VAGA`) eles aparecerem vazios.
- O tempo para voltar a agir (`Bot.respiro`): escolhido no painel, em "Voltar a agir
  depois que você sai do Minecraft": Instantâneo, 10 s, 15 s, 30 s ou 1 min (sem
  escolher, 1 min). Vale também depois de Ligar, muda na hora com o bot ligado e fica em
  `preferencias.json`. Com Instantâneo, o bot volta a agir 1 a 2 s depois de você sair
  do jogo (o laço olha a cada segundo). Os 5 min antes do /home depois de você jogar
  (`CORTESIA`) não mudam.

## O /carteira, o painel em abas e as opções novas (17/12/2026, v4)

- A resposta do `/carteira` no chat (print do dono, `testes/amostras/carteira_chat.png`):
  "Carteira:" em branco (251, 251, 251) e, uma por linha, "Moedas:", "Pontos:", "Almas:",
  "Estrelas:" e "Coroas:". Na linha das moedas, o rótulo é (223, 167, 18) e o valor
  (241, 215, 71), no formato brasileiro: "2.798.178,2". Cada linha tem a sua cor.
- O bot lê a linha com `leitor.ler_no_chat`: acha o rótulo "Moedas:" na cor dele, como
  o `no_chat` (pixel de fonte a pixel de fonte, nas 3 fases), e lê os caracteres
  "0123456789.," na cor do valor, na mesma grade, a partir do fim de "Moedas: ". Com
  duas respostas no chat, vale a de baixo. O recorte do chat é o mesmo do `/sts`
  desativado (`vendedor.recorte_do_chat`).
- O `/carteira` é o primeiro comando de cada ligada (depois do tempo para voltar a agir)
  e depois vem a cada 5 min (`carteira.CADA`), longe da hora da venda (mais de 15 s
  antes). Sem ler: de novo em 1 min; na 3ª seguida, a cada 15 min. O bot espera a
  resposta até 4 s.
- O rendimento do painel é a carteira agora menos a primeira; a média por hora usa os
  momentos das duas leituras. Os cartões continuam pelas vendas (o `vendas.csv`).
- "Só vender" (`Bot.so_vender`): o laço não chama a `rodada` (nem o `/home breed`), e o
  PC abre só pelo `/pc`; um `/pc` que não abre não faz o bot desistir dele.
- "Vender também os 100%" (`Vendedor.vender_100`, `regras.pode_vender(..., vender_100)`).
- O painel usa o ttk com o tema "clam" (o único que aceita todas as cores), e as cores
  de cada tema ficam em `painel.TEMAS`; a barra de título fica escura pelo
  `DwmSetWindowAttribute` (atributo 20).

## O /pc jogando, a venda à mão, o /uar tempo e o abrir com o Windows (20/12/2026, v5.4)

- O dono testou vender jogando na v5.3 (11:40 a 12:04): as vendas saíram, mas o PC
  abria e fechava sem trazer Magikarp ("o Magikarp não foi para o time; devolvido à
  caixa"). Causa: com o Minecraft em foco, a GLFW confere o Shift de verdade a cada
  quadro (`GetKeyState`, só na janela ativa) e solta o Shift que o bot mandou por
  mensagem; o shift+clique virava um clique comum, que pega o Magikarp. Fora do jogo,
  ela não confere e o Shift falso valia. Agora `pc._trazer` pega o Magikarp (clique: ele
  fica no cursor, aparece o "Release") e o solta no slot vazio do time (outro clique).
- Também nesse teste: o seu mouse mexendo no jogo interrompe o bot no meio da venda
  ("sem conferir o slot") e do PC. É esperado: o bot tenta de novo na próxima pausa.
- Vender jogando passou a ser só com VIP (o dono: sem o `/pc`, explorando, não há de
  onde trazer Magikarps).
- A venda à mão: com o jogador jogando, o bot olha a tela a cada 0,5 s (`fundo.olhar`,
  só PrintWindow) e reconhece a confirmação do `/sts` (`vendedor.confirmacao_aberta`: o
  botão cinza do V, 139/102/46, no lugar do slot 2). Vista sem o bot e depois fechada:
  conta como venda dele (a última venda passa a ser aquela). Uma recusa do `/sts` com
  ele jogando também não conta para parar (pode ser uma venda dele que o bot não viu).
- `/uar tempo` (achado pelo dono): "Tempo até o próximo restart: 6h 2min 28s" em verde
  (85, 255, 85) e "Tempo desde o último restart: 1h 25min 49s" em amarelo (255, 255,
  85). O bot lê o valor depois de "restart:" (sem os acentos de "até o próximo" e
  "último"); `leitor.ler_no_chat(..., espacos=True)` lê os espaços entre "6h", "2min" e
  "28s". O print do dono é `testes\amostras\uar_tempo_chat.png` (o chat em 4 x 0,8187).
- Notificações: o clique (NIN_BALLOONUSERCLICK) abre a aba da notificação. Ao fechar o
  painel, ele espera uns segundos escondido antes de apagar o ícone, senão a
  notificação do resumo some junto.

## Vender jogando sem dica, notificações, atualizar sozinho e o modo exploração (20/12/2026, v5.3)

- O primeiro teste de vender jogando (05:33): o /sts abriu e os 5 slots deram "não
  reconhecido"; as imagens da depuração mostram o /sts sem dica nenhuma. O aviso na tela
  era reposicionado a cada 250 ms; cada vez que uma janela se mexe por cima do jogo em
  foco, o Windows manda ao jogo um WM_MOUSEMOVE com a posição do mouse de verdade, e o
  cursor do jogo saía do slot. Agora: o aviso só se mexe quando o texto ou o lugar
  mudam, some antes de o /sts abrir, e `dica_em` põe o cursor de novo no slot 0,12 s
  antes da imagem. Com o jogador jogando, 5 "não reconhecido" tentam de novo em 20 s
  antes de "aguardando novos Magikarps".
- Notificações: `Bot.notificar(título, texto)`, que o painel liga ao balão do ícone
  (`Bandeja.balao`, NIF_INFO). Sem o ícone (terminal, testes), nada.
- "Atualizar agora" (só no exe): baixa `releases/download/<tag>/carsex.exe` para
  `carsex_novo.exe` (confere o tamanho e o "MZ"), desliga o bot e abre o novo com
  `--instalar <pid> <exe>`; ele espera o antigo fechar (até 90 s), copia-se por cima e
  abre o `carsex.exe` (com `--ligar` se estava ligado). O exe atualizado apaga o
  `carsex_novo.exe` ao abrir.

## Testar configuração, as caixas contadas, a pausa, o aviso e a bandeja (20/12/2026, v5.2)

- `Bot.testar_configuracao`: com o bot desligado, o painel cria um bot só para o teste
  (sem vender) numa thread; ligado, vira um pedido do laço (com o jogador fora do jogo).
  Abre e fecha o `/sts` sem clicar, abre o PC como o bot abre e passa por todas as
  caixas de "Nomear boxes". Não usa o `/home`. Ligar fica desligado durante o teste.
- `pc.contar`: os espaços com o ícone vermelho (os shiny, dourados, não). Nas imagens
  de verdade, bate com os espaços vazios (21 + 9 = 30). `pc.estoque` guarda a conta de
  cada caixa de pegar: no "conferir" do começo e depois de cada `_trazer`.
- A pausa (`Bot.pausar`, 15 min) entra antes de tudo no laço: nem com o jogador fora do
  jogo o bot age. O atalho é um `RegisterHotKey` (só ouve; não lê o teclado).
- O aviso (`bandeja.AvisoNaTela`) é uma janela criada uma vez só, ao abrir o painel, que
  depois só fica transparente ou não: mostrar uma janela nova tiraria o foco do jogo.
  WS_EX_NOACTIVATE + TRANSPARENT: não recebe o foco nem os cliques. Fica no alto, no
  meio da janela do jogo. Em `--minimizado`, o foco volta a quem o tinha se qualquer
  janela do painel o tomar.
- A bandeja (`bandeja.Bandeja`) roda numa thread com janela escondida própria; o que o
  painel deve fazer vai por uma fila lida a cada 250 ms. Um segundo painel aberto
  manda um "clique no ícone" para o primeiro aparecer. O ícone e o atalho só existem no
  painel de verdade (`iniciar_extras`, no `main`): nos testes, apareceriam na tela do
  dono e tomariam o atalho do bot ligado.
- A versão nova: `api.github.com/.../releases/latest` (público, com User-Agent
  "carsex"), ao abrir e a cada 6 h.

## O /sts enquanto você joga (20/12/2026, v5.1)

O dono, explorando, esquecia o `/sts` a cada 2 min: com a opção marcada, o bot vende com
ele no jogo. Como funciona (`coletor.vender_com_voce`):

- Só na hora da venda (`vendedor.proxima` e `liberada()`, sem a antecedência: o `/sts`
  não fica aberto esperando) e numa pausa do jogador: `fundo.parado_ha()` lê o
  `GetLastInputInfo` (as mensagens do bot não contam) e dá 0 com um botão do mouse
  apertado (quebrando um bloco). Segurar uma tecla repete a entrada, então andar também
  conta como mexendo. Pausa de 1,5 s (`PAUSA_SUA`).
- A imagem precisa estar sem menu (a mira à vista), sem a pausa e sem o chat aberto
  (`visao.chat_aberto`). O campo do chat é uma faixa de preto pela metade de 2 a 14 px de
  interface acima do pé da tela, de ponta a ponta: na borda de cima (ou de baixo) cada
  pixel fica com metade do brilho do vizinho. Nas 1.109 imagens da caixa-preta e nas
  139 do amigo, a borda bate em no máximo 9% dos pontos; desenhada, em 68% ou mais
  (reduzida, a imagem borra a borda). Vale 50%.
- `fundo.mesmo_com_voce()` deixa o bot agir com o jogo em foco só dentro do `with`. Ali,
  `limpar_tela` não aperta Esc fora do `/sts` e do PC (`fundo.menu_do_bot`, que o
  coletor preenche): sem a mira num fundo cinza, o Esc abriria a pausa do jogador. A
  pausa aberta, com ele no jogo, é dele: o bot espera.
- O `/sts` que não abre (uma tecla do jogador no meio do "/sts") não conta para as 5
  falhas que param o bot; depois de 3 seguidas, espera 3 min.
- Com VIP, a venda traz outro pelo `/pc` (só o `/pc`: nada de andar até o PC ao lado).
  Sem VIP, nada de PC: sem Magikarp para vender, aguarda e confere de novo a cada 5 min
  (`SEM_MAGIKARP_JOGANDO`), ou na hora em que uma venda com ele fora do jogo der certo.
- Só Magikarp, pelas regras de sempre: um Pokémon da exploração é "não reconhecido" na
  dica e fica no time. O time cheio deles não tem vaga: nada vendido nem trazido.
- Interrompido no meio (o jogador mexeu o mouse no `/sts`, por exemplo), fecha o `/sts`
  ou o PC que abriu.
- Não testado no jogo de verdade até 20/12/2026.

## O HA, as caixas pelo nome e a caixa de guardar (20/12/2026, v5)

- O HA (habilidade oculta) está na dica do /sts, numa linha "HA: Não" em verde escuro
  (0, 170, 0), itálico, entre o "Paradox" e a "Habilidade". As duas imagens da dica que o
  bot tem (`sts_dica.png` e `amostra_dica.png`) leem "HA: N" na fonte do jogo do dono.
  "HA: Sim" não foi visto no jogo: o teste o desenha. Sem a linha (HA não lido), não
  vende.
- O título da caixa é desenhado com a Unifont em negrito, como os textos do PC (veja a
  seção abaixo), e o desenho de "Magikarp 100" bate pixel a pixel com um print do dono
  (o título tem 26 pixels de altura na tela de referência: o `ref_box1` cortava as 2
  linhas de baixo, sem tinta no "Box"). O bot mede a largura dos pixels brancos do título
  e compara só com os nomes dessa largura, na posição achada (±2 pixels): uns
  centésimos de segundo por olhada, com as 50 caixas. "Box 1" e "Box 2" começam no mesmo
  x (900), apesar de terem larguras diferentes: o jogo centraliza arredondando.
- `pc_caixa_nomeada*.png`: o `pc_box1` e o `pc_time_cheio` com a faixa do título tirada
  do print do dono (achado no lugar exato pela moldura do PC: 3053 de 3150 pixels iguais).
- Espaço vazio da caixa: no quadrado de ±45 pixels em volta do centro, uma cor só (o
  ocupado tem mais de 20).
- Guardar: clique esquerdo no Pokémon do time (ele fica no cursor, e o botão "Release"
  aparece), clique num espaço vazio da caixa. Ainda não visto no jogo de verdade: o teste
  é com um PC de mentira. Antes, o bot passa o mouse no slot e confere o nome "Magikarp"
  no painel da esquerda.

## O PC em português e o "só vender" sem VIP (19/12/2026, v5)

- O relato: na máquina de um amigo (sem VIP, área 1920x1057, interface 3), o bot andava
  até o PC ao lado das pastures, clicava, o PC abria, e o bot dizia "o PC da direita das
  pastures não abriu" (e o da esquerda). Na caixa-preta, depois do clique direito, a mira
  some (contraste 3: um menu aberto), e o `esperar_abrir` não reconhece o PC em 4 s. O
  `options.txt` dele: `lang=pt_br`.
- O PC é reconhecido pelo título do painel do time ("Party"), e as caixas pelo título
  ("Box 1"). No `pt_br.json` do Cobblemon 1.8.1: `ui.party` = "Equipe",
  `ui.pc.box.title` = "Pasta %1$s", `ui.pc.release` = "Soltar". O nome da espécie é
  "Magikarp" nos dois.
- A fonte desses textos é a `minecraft:uniform` (a Unifont, que vem nos arquivos do jogo,
  `font/unifont.zip`), em negrito, com cada pixel da fonte em 0,5 pixel de interface (2x2
  na tela de referência). O desenho que bate pixel a pixel com os 6 `ref_*.png` em inglês:
  cada letra recortada nas colunas que ela usa (largura `w`), desenhada duas vezes (a
  segunda 1 pixel de fonte à direita: o negrito), avançando `2*(w//2) + 3` pixels de
  fonte; o espaço avança 10. Com ele saíram os `ref_party_pt`, `ref_box1_pt` a
  `ref_box3_pt` e `ref_release_pt`, nas mesmas margens dos ingleses.
- Onde o texto em português fica: o bot não sabe se o PC alinha esses títulos pela
  esquerda, pelo centro ou pela direita, e confere os três, com 2 pixels (da tela de
  referência) de folga para cada lado. O primeiro que bate fica guardado (`pc._ultimo`)
  e é o primeiro conferido na vez seguinte.
- Sem imagem de verdade do PC em português, o teste usa as imagens de verdade em inglês
  com os textos trocados (`testes/amostras/pc_*_pt.png`: o texto em inglês apagado com
  a cor do fundo ao lado, o português desenhado no centro). O `teste_telas.py` as
  redesenha em outras telas e escalas, como as outras imagens do PC. A conferir no jogo
  de verdade, em português.
- Só vender sem VIP: o dono pediu clique esquerdo no PC depois do `/home pc`. O bot usa o
  direito (o que abre o PC; o esquerdo bate no bloco). Sem o PC abrir, ele usa o
  `/home pc`, espera 4 s pelo teleporte e tenta abrir 2 vezes. O PC da frente que não
  abre é o sinal de que saiu de lá: o "só vender" não olha as pastures.
- O tempo de cortesia (o de "voltar a agir") passou a contar de `esperar_desde`, e não
  de `ligou_em`, que conta o rendimento da sessão.

## A coleta de perto, a olhada a cada 5 s, o spawn e a chave VIP (18 e 19/12/2026, v4.5)

- O dono notou a coleta inconsistente. Na caixa-preta, agachado e de perto de um ninho,
  a palha dele encostava na do vizinho e virava uma mancha só, larga demais para ser
  ninho: o bot perdia a fileira ("não consegui ficar na frente") ou achava que não havia
  ovo. Agora (`visao._separar`) a mancha grande que não encosta na borda da imagem é
  dividida pela palha firme (`PALHA_ESCURA`: o canal mais forte acima de 0,65 do
  percentil 75 da mancha), se der 2 ou mais pedaços de ninho. A mancha que encosta na
  borda (o chão cor de palha) não é dividida: dividida, dava uma fileira falsa em
  `amostra_camera_torta.png`.
- O texto laranja do chat (as mensagens do reinício, 10 linhas, na fonte original:
  `teste_telas.py`) também se partia em pedaços do tamanho de ninhos e dava uma fileira
  falsa uns 170 px abaixo da mira. Os pedaços de texto enchem no máximo 0,35 do retângulo
  em volta deles; os de ninho, em geral de 0,5 a 0,8. Só valem os que enchem 0,4 ou mais
  (`ENCHIMENTO`): nas imagens gravadas, isso tirou uma fileira só (016394, andando
  agachado) e o ninho "com ovo" que a divisão via no menu de pausa (000703).
  A altura dos pedaços não serve para isso: depende de quantas linhas o chat tem.
- O ovo embaixo da mira: a busca do ovo tirava uma área grande em volta da mira; agora
  tira só os braços da cruz (`_na_cruz`). O `ninho_na_mira` fica com o ninho mais perto
  da mira (na altura dela) que tem forma de ninho.
- Medido nas imagens gravadas (922; 742 comparáveis): os 4 ninhos em 381 (a v4, 182;
  o código de 18/12, 243); a única perda, 000697, tinha mesmo um ninho coberto. Nos 23
  cliques gravados, com o resultado depois (ovo coletado ou menu aberto), acerta se
  havia ovo em 23 (a v4, 13, e o código de 18/12, 9: nos outros, não via ninho na mira
  ou não via o ovo). No jogo, de 18/12 19:22 a 19/12 01:30, o código de 18/12 disse
  "de perto, não tem ovo" 42 vezes com o ovo lá (ele ficava para a rodada seguinte).
  Tempos: a imagem (PrintWindow) leva uns 48 ms, o `achar_ninhos` de 105 a 185 ms
  (antes, de 80 a 126).
- Antes de clicar, o bot confere de perto (`ninho_na_mira`) e não clica em ninho
  vazio (o clique abriria o menu da pasture). O ninho vazio de perto fica de fora das
  rodadas e das olhadas por 90 s (`VAZIO_DE_PERTO`).
- Entre as rodadas (de 5 em 5 min), uma olhada a cada 5 s (`OLHAR`): uma imagem e o
  `achar_ninhos`, uns 3% de um núcleo. Ovo fora dos 90 s, ou os 4 ninhos sumidos, e a
  rodada começa na hora, se a venda não for nos próximos 20 s (`FOLGA_VENDA`). Na
  rodada, cada ninho leva até uns 8 s (`POR_NINHO`): perto da venda, o resto fica para
  depois dela.
- Fora das pastures: depois de esperar 11 s pelo chat, a rodada que não vê os 4 ninhos
  marca `fora_desde`. A partir dali o laço só vende e, depois de cada venda ou tentativa
  no `/sts`, chama o `tentar_voltar` (o primeiro na hora; no máximo 1 `/home` a cada
  90 s, `VOLTAR_A_CADA`, porque o `/sts` que não abre tenta de novo em segundos). Entre
  uma coisa e outra, uma olhada a cada 5 s percebe a volta (o dono trouxe o personagem,
  por exemplo). Nunca para por estar fora. Sem VIP, fora das pastures, não abre o PC.
- Vendo ovo e sem pegar nenhum por 20 min (`SEM_PEGAR_SUSPEITO`), o bot usa o
  `/home breed`: a câmera pode ter virado.
- A chave VIP (`Bot.vip`, `preferencias.json` "vip"): desligada, o `abrir_pc` nem tenta o
  `/pc`. Religada com o bot ligado, o `/pc` volta a ser tentado.
- No jogo de verdade (19/12, 02:34): o v4.5 leu a carteira, vendeu, abriu o PC pelo
  `/pc`, pegou os 4 ovos que esperavam e, nas olhadas de 5 em 5 s, pegou cada ovo novo
  em seguida (02:35:36, 02:35:52, 02:36:10, 02:37:10). Uns 15% de um núcleo num minuto
  com venda, PC e coleta.
- O painel tomava o foco: o `_barra_de_titulo` chamava o `SetWindowPos` sem o
  `SWP_NOACTIVATE`, que ativa a janela. Até o painel escondido do `teste_painel.py
  --escondido` tirava o Minecraft da frente (o bot do dono "retomava" no meio do teste).
  Com a flag (0x37), o teste roda sem mudar a janela da frente.
