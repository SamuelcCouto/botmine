# Versões do carsex

As versões que vão para quem usa o bot. A v1 e a v2 foram mandadas em zip; a partir da
v3, ficam nas [releases do GitHub](https://github.com/SamuelcCouto/botmine/releases).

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
