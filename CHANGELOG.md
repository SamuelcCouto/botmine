# Versões do carsex

As versões que vão para quem usa o bot. A v1 e a v2 foram mandadas em zip; a partir da
v3, ficam nas [releases do GitHub](https://github.com/SamuelcCouto/botmine/releases).

## v5.4 (20/12/2026)

- **O /pc com você jogando, corrigido:** com o jogo em foco, o bot abria o PC e
  fechava sem trazer nenhum Magikarp. O Minecraft soltava sozinho o Shift do
  shift+clique. Agora o bot pega o Magikarp na caixa e o solta no slot vazio do time,
  com dois cliques, sem Shift.
- **Vender enquanto joga só com VIP:** sem o /pc, explorando, não há de onde trazer
  Magikarps. Sem VIP, a opção e o Modo exploração ficam apagados.
- **A sua venda à mão:** o aviso "/sts em 4 s" serve também para você vender. Se você
  vender, o bot percebe (vê a confirmação do /sts), segue o ritmo a partir da sua venda
  e traz outro Magikarp pelo /pc numa pausa sua. Se você não vender, o bot vende.
- **O reinício do servidor:** o bot manda o /uar tempo de tempos em tempos (nunca com
  você jogando, mais vezes perto do reinício). A aba Rendimento mostra quando o servidor
  reinicia. Cada leitura, cada /sts desativado e cada ida para o spawn ficam anotados
  em reinicios.csv. Ao ligar, o Registro mostra os reinícios já vistos e o intervalo
  entre eles, para descobrir se há um padrão.
- **Resumo ao pausar e ao desligar:** uma notificação com as vendas, a carteira e os
  ovos da sessão. Ao pausar, ela diz também a que horas o bot volta e o que vai fazer.
- **A notificação abre o painel:** clicada, ela abre a aba certa (o Registro quando o
  bot parou, o Rendimento no resumo).
- **Abrir com o Windows:** uma opção nas Configurações. O carsex abre perto do relógio,
  sem ligar. Quando você abre o Minecraft, a notificação "Vai breedar hoje?" lembra
  que ele está ali; clicada, abre o painel.
- **Limpeza:** ao ligar, o bot apaga as imagens da depuração e as paradas gravadas com
  mais de 7 dias.

## v5.3 (20/12/2026)

- **Vender enquanto joga, corrigido:** com o jogo em foco, o bot abria o /sts e não via
  a dica dos Pokémon, então não vendia nada. Agora o aviso na tela some antes de o /sts
  abrir, e o bot recoloca o cursor no Pokémon antes de ler a dica. Se mesmo assim não
  reconhecer ninguém, tenta de novo em 20 s antes de concluir que acabaram os
  Magikarps.
- **Notificações no lugar dos bipes:** quando o bot para, quando o time enche dos que
  ficam e quando a caixa de guardar enche, sai uma notificação do Windows do ícone perto
  do relógio.
- **Magikarps acabando:** no "Só vender", uma notificação avisa quando os Magikarps das
  caixas dão para menos de 30 min de vendas, e quando acabam.
- **Atualizar agora:** na faixa de versão nova, o bot baixa a versão nova, desliga,
  troca o carsex.exe e abre de novo (ligado, se estava).
- **Modo exploração:** um botão nas Configurações (e no menu do ícone perto do relógio)
  liga "Só vender" e "/sts enquanto você joga" num clique. Clicando de novo, volta como
  estava.

## v5.2 (20/12/2026)

- **Testar configuração:** um botão nas Configurações que confere tudo de uma vez, sem
  vender nada: o jogo aberto, o F3+P, a tela, o chat, as pastures, o /sts e o PC com as
  caixas de "Nomear boxes". O Registro mostra um item por linha (✔ certo, ! aviso, ✘ a
  corrigir).
- **Magikarps nas caixas:** ao abrir o PC, o bot conta os Magikarps das caixas de pegar.
  A aba Rendimento mostra quantos restam e até que horas eles dão para vender.
- **Versão nova:** quando sai uma versão nova no GitHub, uma faixa no alto do painel
  avisa, com o botão "Baixar".
- **Pausar:** um botão no alto do painel (e o atalho Ctrl+Alt+P, que funciona até de
  dentro do jogo) deixa o bot parado por 15 min. De novo, retoma.
- **Aviso na tela:** com "/sts enquanto você joga", um aviso aparece no alto do jogo
  5 s antes do /sts ("/sts em 4 s"), para você soltar as teclas. Ele não tira o foco
  nem pega os cliques.
- **Bandeja do Windows:** minimizado, o painel vai para perto do relógio. Um clique no
  ícone o abre de novo; o botão direito tem Pausar e Desligar.

## v5.1 (20/12/2026)

- **/sts enquanto você joga:** uma caixinha nova nas Configurações. Marcada, o bot
  segue vendendo no /sts a cada 2:05 mesmo com você jogando, para você explorar sem
  esquecer a venda. Ele espera uma pausa sua (1,5 s sem tecla nem clique), com nenhum
  menu e nenhum chat aberto, e só então abre o /sts. Com VIP, depois da venda traz
  outro Magikarp pelo /pc; sem VIP, vende os Magikarps que estão no time e, quando
  acabam, para e aguarda novos (confere de novo a cada 5 min). Com você jogando, ele
  não coleta os ovos, não anda e não usa o /home.
- **Só Magikarp:** as regras de venda são as mesmas de sempre. Os Pokémon que você
  pega explorando nunca são vendidos, nem o slot 1, shiny, HA ou o que o bot não
  conseguiu ler. Antes de cada venda, ele lê a dica de novo na tela de confirmação.

## v5 (19/12/2026)

O PC com o jogo em português, o HA, as caixas com o seu nome, o "só vender" sem VIP e
as homes com o seu nome.

- **Jogo em português:** o PC abria e o bot não o reconhecia, fechava e dizia que o PC
  não abriu. Em português o PC escreve "Equipe" no lugar de "Party", "Pasta 1" no lugar
  de "Box 1" e "Soltar" no lugar de "Release". Agora o bot conhece os dois idiomas, e
  as caixas "Pasta 1" a "Pasta 3" valem como as "Box 1" a "Box 3".
- **Só vender sem VIP:** deixe o personagem parado de frente para um PC; o bot abre esse
  PC e traz os Magikarps. Ao marcar "Só vender" sem VIP, o painel avisa disso. Se o
  servidor mandar todo mundo para o spawn, o bot usa o `/home pc` (uma home marcada de
  frente para o PC) para voltar.
- **HA:** Magikarp com habilidade oculta (a linha "HA" da dica do /sts) não é vendido,
  como o shiny.
- **Nomear boxes:** nas Configurações, escolha de quais das 50 caixas do PC o bot pega
  os Magikarps (de começo, Box 1 a 3) e o nome de cada uma no seu jogo, para quem
  renomeou as caixas.
- **Caixa de guardar:** quando o time enche de Magikarps que ficam (100%, shiny, HA), o
  bot os leva para a caixa de guardar escolhida em "Nomear boxes" e traz outros.
- **Homes:** nas Configurações, os nomes da home de frente para as pastures (`breed`) e
  da de frente para o PC (`pc`). Quem marcou `/home fazenda`, por exemplo, escreve
  `fazenda` ali.

## v4.5 (19/12/2026)

A coleta dos ovos mais firme, a chave VIP, o spawn e o painel mais enxuto.

- **Coleta:** o bot passou a reconhecer os ninhos também agachado e de perto, quando a
  palha de um ninho encosta na do vizinho, e a ver o ovo bem embaixo da mira. Nas
  imagens gravadas, ele achou os 4 ninhos em 381 de 742 (a v4, em 182). Antes de
  clicar, ele confere de perto se o ovo está mesmo lá (acertou nos 23 cliques
  gravados): ninho vazio não abre mais o menu da pasture.
- **Ovos mais rápidos:** entre as rodadas, o bot dá uma olhada nas pastures a cada 5 s.
  Viu ovo, vai buscar na hora (antes, esperava a rodada seguinte, de 5 em 5 min). O
  ninho que de perto estava vazio fica de fora por 1 min e meio.
- **Chave VIP**, nas Configurações (começa ligada): com VIP, o PC abre pelo `/pc` e, se
  ele não abrir, pelo bloco de PC ao lado das pastures. Sem VIP, o bot nem tenta o
  `/pc`: vai direto ao PC ao lado das pastures.
- **Spawn:** quando não vê as 4 pastures (o servidor mandou todos para o spawn), o bot
  só vende e, depois de cada venda, usa o `/home breed` para voltar (o primeiro, na
  hora). Ele nunca para por isso: a caixa "seguir só vendendo" saiu, porque agora é
  sempre assim. Vendo ovos sem conseguir pegar nenhum por 20 min, ele também usa o
  `/home breed`.
- **Painel:** o Rendimento ficou com quanto a carteira subiu desde que ligou (com a
  hora da última leitura ao lado), a contagem até a próxima venda em destaque e, pelas
  vendas, a última hora e a média por minuto. As Configurações vieram antes do
  Registro, com menos texto.

## v4 (17/12/2026)

O painel novo, em abas, e o rendimento pela carteira.

- **Rendimento pela carteira:** o primeiro comando do bot ao ligar é o `/carteira`. O
  registro diz "Você começou a executar com X na carteira", e o bot confere de novo a
  cada 5 min. O número grande do painel passou a ser quanto a carteira subiu desde que
  ligou, com a média por hora e por minuto. Os cartões (última hora, hoje, desde
  sempre) continuam pelas vendas no `/sts`.
- **Abas:** Rendimento (só os números), Registro (só o que o bot escreve) e
  Configurações (as escolhas, que valem na hora, mesmo com o bot ligado, e ficam
  guardadas para a próxima vez).
- **Só vender:** uma opção para o bot não coletar os ovos: ele vende e traz Magikarps
  das Box 1 a 3 pelo `/pc`, onde o personagem estiver, sem andar e sem o `/home breed`.
- **Vender também os 100%:** uma opção para vender os Magikarps com IVs 100% (começa
  desmarcada). Shiny e o Pokémon do slot 1 nunca são vendidos.
- **Tema escuro:** o botão no canto troca entre o claro e o escuro.
- A caixa "seguir só vendendo se as pastures não voltarem" também passou a ficar
  guardada.

## v3 (14/12/2026)

O bot passou a se chamar **carsex** (antes, "Bot das pastures"). Para quem tinha o
antigo: feche o painel dele, ponha o `carsex.exe` na mesma pasta e apague o
`Bot das pastures.exe`. As vendas e o resto continuam valendo.

- Depois de o servidor reiniciar, o `/home breed` demora para funcionar: o bot insiste (a
  cada 10 s nas primeiras 20 vezes, depois a cada 2 min) e segue vendendo enquanto isso.
  Sem a caixa "seguir só vendendo", só para depois de mais de 1 hora; com ela, nunca.
- Botões no painel para o tempo de voltar a agir depois que você sai do Minecraft:
  Instantâneo, 10 s, 15 s, 30 s ou 1 min (antes, sempre 1 min). A escolha fica guardada.
- Ovos na luz laranja do fim de tarde: o bot passou a vê-los (compara o ovo com a palha
  do próprio ninho).
- No spawn, armaduras douradas, a barra de fome e as mensagens laranja do chat não contam
  mais como ninhos.
- O PC aberto numa caixa de outro nome (a última do PC, por exemplo): o bot tenta primeiro
  a seta da direita, porque o PC dá a volta; antes, podia passar por 49 caixas até a
  Box 1. E, logo depois da venda, ele espera o slot vendido aparecer vazio no PC antes de
  trazer o Magikarp (antes, às vezes abria o PC e não trazia nada).
- Uma tela que o Esc não fecha (o mundo carregando) não para mais o bot na hora: ele
  tenta de novo por até 5 min.
- O `/sts` que já tinha aberto e para de responder (o servidor reiniciando) é tentado a
  cada 3 min, em vez de parar o bot na 5ª vez.
- O painel mostra a versão.

## v2 (14/12/2026)

- O bot lê também a letra original do Minecraft, além da do pacote de recursos do dono.
  Em outra máquina, ele não reconhecia os Magikarps e não vendia.
- Com a interface em 2, os espaços vazios da barra de itens pareciam uma fileira de
  ninhos, e o bot andava para o lado errado.
- O LEIA-ME pede o jogo em inglês (o PC em português não é reconhecido) e a mira na
  altura dos ninhos.

## v1 (13 para 14/12/2026)

A primeira versão em exe. Coleta os ovos das 4 pastures; vende Magikarps no `/sts` a cada
2:05; traz Magikarps das Box 1 a 3 do PC (pelo `/pc` ou por um PC ao lado das pastures);
volta às pastures pelo `/home breed`; segue coletando quando o servidor desativa o `/sts`
antes de reiniciar; mostra no painel quanto rendeu; e guarda uma caixa-preta do que fez.
