# carsex

Bot para o servidor de Cobblemon "Planeta Cobblemon" (Minecraft 1.21.1 Fabric, perfil do
Modrinth). Coleta os ovos de 4 pastures lado a lado, vende Magikarps no `/sts` a cada 2:05
e, depois de cada venda, traz Magikarps das Box 1 a 3 do PC para o time. Roda também nas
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
  chocarem 2x mais rápido), shiny ou Pokémon cuja dica não deu para ler. IVs 100%, só
  com a opção "Vender também os Magikarps 100%" marcada no painel (começa desmarcada;
  pedida pelo dono na v4).
- O bot fala com o jogo só por mensagens de janela (PostMessage) e lê a imagem por
  PrintWindow. Não usa o mouse nem o teclado de verdade: o dono usa o PC ao mesmo tempo.
- Nada que disfarce o bot de jogador humano.
- Com a opção de vender os 100% desmarcada, tirá-los do time fica com o dono, à mão, de
  propósito ("pra não ficar anti jogo"). Não automatizar outro jeito de tirá-los.
- O rendimento é medido pela carteira: o primeiro comando de cada ligada é o
  `/carteira` (o servidor responde no chat "Moedas: 2.798.178,2"); o bot escreve "Você
  começou a executar com X na carteira" e confere de novo a cada 5 min.
- Ritmo do `/sts`: clicar no Pokémon 2:05 depois do V anterior (os 2 min do servidor mais
  5 s de folga).
- Sem ver as pastures (o servidor manda todos para o spawn), o bot usa `/home breed`: a
  home que o dono marcou de frente para as pastures. Depois de reiniciar, o servidor
  demora um tempo indefinido para o `/home` funcionar (responde "Teleportando..." e não
  teleporta): o bot insiste (a cada 10 s nas primeiras 20 vezes, depois a cada 2 min),
  vendendo enquanto isso; sem a caixa "seguir só vendendo", para depois de mais de 1 hora.
- Perto de reiniciar, o servidor desativa o `/sts` ("O comando /sts está desativado no
  momento.") e depois manda todos para o spawn. Isso não é falha: o bot segue coletando
  os ovos, tenta o `/sts` de novo a cada 3 min e, de volta do spawn pelo `/home breed`,
  na hora.
- O bot só mexe nas caixas "Box 1", "Box 2" e "Box 3" do PC (pega da 1; a 2 e a 3 quando
  a anterior acaba). Sem achar uma delas em 53 passadas de caixa, desliga avisando que a
  configuração das boxes está incorreta e pede para conferir se as 3 existem.
- O PC abre primeiro pelo `/pc` (que no servidor é do VIP; o dono tem). Só se ele não abrir,
  o bot usa um bloco de PC colado nas pastures, na fileira delas: à direita da 4ª e/ou à
  esquerda da 1ª. Clique direito no bloco abre a mesma tela do `/pc`.

## Como usar
- Dois cliques em `carsex.pyw` ou no atalho "Abrir carsex", na área de trabalho, abrem o
  painel. Em cima, sempre à vista: a situação, Ligar, Desligar e o botão do tema (claro
  ou escuro). Fechar a janela também desliga. Três abas:
  - Rendimento: em destaque, quanto a carteira subiu desde que ligou (sem leitura da
    carteira, a soma das vendas), com quanto começou e quanto tem, a média por hora e
    por minuto; cartões pelas vendas (última hora, hoje, vez anterior ligado, de
    `sessoes.csv`, e desde sempre), a projeção do dia, o aproveitamento (vendas feitas /
    possíveis, 1 a cada 2:05), os ovos e a contagem até a próxima venda.
  - Registro: só o que o bot escreve.
  - Configurações: valem na hora, com o bot ligado, e ficam em `preferencias.json`.
    "Voltar a agir depois que você sai do Minecraft" (Instantâneo, 10 s, 15 s, 30 s,
    1 min; sem escolher, 1 min): o tempo sem você no jogo (e depois de Ligar) até o bot
    mexer nele. "Só vender, sem coletar": não coleta, não anda, não usa o `/home breed`;
    vende e traz das Box 1 a 3 só pelo `/pc`. "Seguir só vendendo se as pastures não
    voltarem": longe das pastures, o bot insiste no `/home breed` e segue vendendo
    (abrindo o PC só pelo `/pc`); se em mais de 1 hora não voltar, marcada ele segue
    assim, desmarcada ele para. "Vender também os Magikarps 100%". E "Salvar gravação",
    que guarda o que houve nos últimos minutos. As Box 1 a 3 valem sempre.
- `pythonw carsex.pyw --ligar --so-vendendo` abre o painel já ligado e com a
  caixa marcada (para religar sem clicar). Com `--minimizado`, ele abre minimizado e
  devolve o foco a quem o tinha: use sempre ao religar com o dono no PC (o Tk ignora o
  "minimizado e sem foco" do STARTUPINFO e do `start /min`). Fechar o painel (WM_CLOSE)
  desliga com segurança.
- Pelo terminal: `python coletor.py --vender` (sem `--vender`, só mostra o que venderia).
  Ctrl+C no meio de uma venda pode vender sem registrar: o painel não tem esse problema.
- Para compartilhar: `python gerar_exe.py` gera o exe (PyInstaller, um arquivo só, sem
  precisar de Python), confere-o escondido (`--verificar`: desenha o painel numa área de
  trabalho invisível, sem tirar o foco) e refaz `carsex.zip`: a pasta "carsex" com o
  `carsex.exe` e o `LEIA-ME.txt` (abrir, preparar o jogo, usar). O exe leva só o
  código, `ascii.png`, `ascii_original.png`, `ref_*.png` e `bot.ico`: nada de vendas,
  registro, depuração, gravação, amostras, testes, `CLAUDE.md` ou `FLUXO.md`. Refazer o
  zip quando o código ou o LEIA-ME mudarem. O exe guarda os dados na pasta dele e recusa
  abrir de dentro do zip.

## Versões e GitHub
- Repositório público: https://github.com/SamuelcCouto/botmine (branch `main`). Os amigos
  baixam o bot das releases: o `carsex.zip` na primeira vez e, para atualizar, só o
  `carsex.exe` (o `gerar_exe.py` deixa os dois na pasta). Os links "versão mais nova" do
  README e do LEIA-ME só funcionam se os arquivos da release se chamarem sempre assim.
- Nunca vão para o git (estão no `.gitignore`): `vendas.csv`, `sessoes.csv`,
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
- `painel.py`: a janela (abas, temas) e os indicadores. `coletor.py`: o laço (o
  /carteira, coleta, venda, PC; o PC ao lado das pastures). `carteira.py`: o /carteira
  (manda e lê as moedas no chat). `vendedor.py`: venda no /sts e as contas (vendas.csv, sessoes.csv).
  `regras.py`: o que pode ser vendido. `pc.py`: das Box 1 a 3 para o time (acha as caixas
  pelo nome). `lugares.py`: onde ficam os dados (a pasta do bot ou do exe), os recursos
  (dentro do exe) e a versão (`VERSAO`). `gerar_exe.py`: o exe e o zip.
  `visao.py`: ninhos, ovos e menus na imagem. `leitor.py`: lê a dica do /sts e as mensagens
  do chat (em qualquer tamanho do texto do chat; também um valor depois de um rótulo,
  como as moedas) com as fontes que o bot conhece.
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
  Dá a "vez anterior ligado" do painel. As linhas de antes da v4 não têm a carteira: o
  bot lê as colunas pela posição.
- `preferencias.json`: o que se escolhe no painel e fica para a próxima vez (as
  Configurações e o tema). Sem ele: 1 min, opções desmarcadas, tema claro.
- `registro.txt`: tudo o que o painel mostrou (passou de 1 MB, vira `registro_antigo.txt`).
- `gravacao/`: a caixa-preta. `eventos.txt` (cada tecla, clique, imagem e o que foi
  reconhecido, com milésimos), `fotos/` (uma por minuto, 3 h) e `paradas/` (uma pasta por
  parada: resumo, eventos de 30 min, imagens dos últimos minutos uma a uma). Quando o
  dono disser que o bot parou, começar pela pasta mais nova de `paradas/`.
- `depuracao/`: imagens de quando algo não foi reconhecido.
- `ref_*.png`: textos do /pc usados como referência (o título das caixas: `ref_box1` a
  `ref_box3`). `amostra_*.png` e `testes\amostras`: imagens do jogo para testar a visão.
  `bot.ico`: o ícone do ovo.

## Testes
Na pasta do bot:
- `python testes\teste_vendedor.py`: casos raros da venda (inclusive o `/sts` desativado
  pelo servidor, com a imagem de verdade), a opção de vender os 100% e o `sessoes.csv`
  antigo e novo, com um jogo de mentira.
- `python testes\teste_painel.py`: o painel com o bot de verdade e um jogo de mentira (abre
  a janela por uns 20 s; com `--escondido`, roda sem mostrar a janela, para não tirar o
  foco de quem está usando o PC), inclusive o `/carteira` como primeiro comando (com a
  resposta de verdade), o tempo para voltar a agir, "só vender" e "vender os 100%"
  trocados com o bot ligado, e o tema escuro.
- `python testes\teste_telas.py`: outras telas e escalas de interface, com imagens do jogo
  redesenhadas, e a mensagem do `/sts` desativado no chat, desenhada como o jogo desenha
  (em cada tela e tamanho do texto do chat), nas duas fontes; as mensagens laranja do
  servidor no chat cheio (não são ninhos); imagens de uma outra máquina de verdade
  (`outra_maquina_*.png`), do spawn (`spawn_*.png`: nenhuma fileira) e das pastures na
  luz laranja do fim de tarde (`pastures_luz_laranja.png`: os ovos); a resposta do
  `/carteira` (a de verdade, `carteira_chat.png`, e desenhada em cada tela, tamanho do
  chat e fonte).
- `python testes\teste_pausa.py`: menu de pausa e telas fora do jogo (desenhadas, nas
  duas fontes, e uma real), `limpar_tela` (e a tela que o Esc não fecha, como o jogo
  carregando), o `/home breed` (e o servidor que demora a teleportar depois de
  reiniciar), a caixa-preta e o laço (o `/carteira` primeiro, e o "só vender"), com um
  jogo de mentira.
- `python testes\teste_pc.py`: a busca das Box 1 a 3 (fora de ordem, faltando, 53
  passadas, o PC aberto na última caixa), o reabastecer (e a espera do slot vendido
  aparecer vazio), o `/pc` e o PC ao lado das pastures (e o "só vender", que não anda),
  o ninho da mira e as contas do painel, com um PC de mentira.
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
