# Circadian Layers: guia de utilização

> **Estado:** versão 1.0. Os valores por omissão seguem as referências citadas
> abaixo e o uso real; adapte-os à sua casa com as intensidades da casa, o desvio
> de cor da noite e as definições de cada divisão. Este guia é atualizado a cada
> versão.

## O que faz

O Circadian Layers ilumina cada divisão **com a luz certa, no branco certo, no
momento certo**. Para cada divisão calcula um objetivo de luz que segue o sol e
as recomendações sobre luz e sono (Brown et al., *PLOS Biology*, 2022) e
reparte-o pelas lâmpadas de acordo com a sua potência real em lúmens e a sua
camada.

## Princípios

### Camadas

Cada lâmpada pertence a uma camada:

| Camada | Exemplos | Quando domina |
|---|---|---|
| Teto | candeeiros de teto, focos embutidos | sol alto |
| Ambiente | candeeiros de pé e de mesa, apliques | sol baixo e fim do dia |
| Tarefa | candeeiro de secretária, luz sob armário | quando é ligada, ou na cena Trabalho |
| Noite | luzes de presença, fitas âmbar baixas | à noite |

De dia a luz vem de cima e ao fim do dia desce, com transições suaves. Se uma
divisão não tiver lâmpada numa camada, outra camada assume a sua parte.

### Objetivos de luz por divisão

Cada divisão tem um objetivo em lux, definido pelo seu uso (corredor, sala,
cozinha, quarto, escritório, casa de banho, escada) e pela sua área. A integração
converte-o em lúmens e reparte-os pelas lâmpadas em proporção à sua potência, para
uma luz uniforme. Uma lâmpada pode ser marcada como *lâmpada principal* da sua
camada: é usada primeiro e as outras completam. As lâmpadas nunca descem abaixo do
seu nível mínimo de regulação, onde muitas cintilam.

A opção **ocupante com maior necessidade de luz** aumenta os objetivos da divisão
em 50 %, por exemplo para uma pessoa com baixa visão.

Três intensidades, em % dos objetivos predefinidos, definem a quantidade de
luz: **Intensidade da manhã** (depois de acordar, enquanto o sol ainda está
baixo; junta-se à do dia antes de a manhã acabar), **Intensidade do dia** e
**Intensidade da noite**. São definições da casa (opções da integração, 100 %
por omissão) e podem passar de 100 % para mais luz. Cada divisão pode substituir
qualquer uma delas pelo seu próprio valor nas suas definições; deixe o campo da
divisão vazio para usar o da casa. À noite, o teto circadiano continua a
aplicar-se, por isso uma intensidade da noite alta pode ser cortada.

As opções da integração têm também um **Desvio de cor da noite** em kelvin:
desloca os tetos de cor da noite e a cor noturna de todas as divisões; −300 K
torna todas as noites mais quentes.

O **Branco mais frio** (opcional, nas opções da integração) limita a
temperatura de cor de todas as divisões, por exemplo a 4000 K se 5000 K ao
meio-dia lhe parecer demasiado frio; uma divisão pode ter o seu nas suas
definições. Vazio: sem limite.

Uma divisão também pode ter a sua própria **hora de deitar** (opcional, por
exemplo um quarto de criança). Se estiver definida, a noite, a cor e o modo
noturno da divisão seguem-na; caso contrário a divisão segue a hora de deitar da
casa. O modo sono, a fase da casa e o serviço de hora de deitar continuam comuns
a toda a casa.

O objetivo segue o dia. Começa a descer ao pôr do sol (a 70 % do caminho para o valor
da noite no fim do crepúsculo) e atinge o valor da noite 1 hora antes de deitar.
À noite a luz desce: quando as lâmpadas de ambiente estão na potência máxima, o
teto compensa cada vez menos, e nada na última hora antes de deitar; a divisão
fica então menos iluminada em vez de iluminada de cima.

### Perfis circadianos

Ao fim do dia, a integração limita a luz que chega aos olhos, medida como *EDI
melanópica* (a parte da luz que influencia o sono):

| Perfil | 3 h antes de deitar | 1 h antes de deitar | Noite |
|---|---|---|---|
| Estrito | 10 lx | 10 lx | 1 lx nos quartos, 10 lx no resto |
| Moderado (predefinido) | 30 lx | 10 lx | 3 lx nos quartos, 10 lx no resto |

Com o perfil moderado, a camada Tarefa não é limitada, para continuar a ver a
superfície de trabalho. A temperatura de cor também desce: no máximo 2400 K
3 horas antes de deitar e 2200 K a partir de uma hora antes. Com o céu já
escuro, segue o sol até 2200 K.

A presença nunca liga os candeeiros de Tarefa: um candeeiro de secretária só
acende quando alguém o liga (segue então o brilho e a cor da divisão e apaga-se
com ela), ou nas cenas Trabalho e Limpeza.

Uma exceção: numa divisão com candeeiros de Teto e de Tarefa mas sem candeeiro
de Ambiente, os candeeiros de Tarefa substituem ao fim do dia os de Ambiente em
falta. A presença também os liga então, com suavidade: nada antes do serão,
depois uma parte cada vez maior da luz à medida que a hora de deitar se
aproxima, enquanto o teto se apaga aos poucos (por exemplo, as luzes sob os
armários que substituem os focos de uma cozinha). Fazem o mesmo na luz suave de
uma divisão ligada e à noite sem luz de presença. Esta luz fica abaixo do
limite do serão, mesmo com o perfil moderado. No sensor de decisão da divisão,
`share_from` indica para cada candeeiro a parte da luz que leva por uma camada
que falta na divisão (por exemplo `ambient: 0.4`).

Um terceiro perfil, **Personalizado**, usa os seus próprios valores: o limite
de luz 3 horas e 1 hora antes de dormir, o branco mais frio nesses dois momentos,
os limites noturnos (quartos e outras divisões), a cor noturna e se as lâmpadas
de tarefa ficam isentas. Escolha-o nas definições da casa; os seus valores são
pedidos na página seguinte e partem dos do perfil moderado. Uma divisão pode usar
outro perfil que o da casa nas suas definições (vazio: o da casa).

### Fases do dia

- **Noite**: da hora de deitar até à primeira presença detetada depois da hora de
  acordar (7:00 por predefinição). Sem qualquer presença, a noite termina 3 horas
  depois da hora de acordar.
- **Manhã**: depois de acordar, enquanto o sol está baixo e a subir.
- **Dia**: o resto do dia.
- **Fim do dia**: as 3 horas antes de deitar.

### Noite e despertar

A casa tem uma hora de deitar e uma hora de acordar. Uma divisão pode ter as suas
(**Hora de deitar da divisão**, **Hora de acordar da divisão**), fixas ou lidas de
uma entidade; um campo vazio segue a casa. A luz da divisão, o ajuste dos seus
detetores por período e a opção abaixo usam as horas da divisão.

**Acordar ao primeiro movimento** (opção da divisão, desativada por predefinição)
convém aos quartos. Sem ela, um radar de presença volta ao modo de dia assim que
a noite acaba, vê a pessoa que ainda dorme e acende a divisão. Com ela, a partir
da hora de acordar:

- a divisão sai da noite para os seus alvos de luz como habitualmente, mas os
  seus detetores mantêm o valor de noite e uma presença não a acende (**Decisão**
  mostra *À espera do primeiro movimento*);
- a primeira deteção **nova** acorda a divisão: os valores de dia são enviados e a
  presença volta a acender. Uma deteção já em curso à hora de acordar não conta.
  Quem se vira a dormir conta: dê ao radar um modo ou uma sensibilidade de noite
  que ignore os movimentos pequenos;
- sem qualquer movimento, a divisão acorda na mesma após o **Atraso máximo sem
  movimento** (3 horas por predefinição);
- uma divisão já acesa à hora de acordar mantém a sua luz de noite até lá.

A opção também funciona sem ajuste dos detetores por período: a divisão espera
então apenas por uma nova deteção. As lâmpadas acesas à mão funcionam como
habitualmente. Um reinício durante a espera não acorda a divisão.

**Horas dadas por um horário.** Cada hora de deitar ou de acordar aceita um
`input_datetime` ou um sensor de hora, por exemplo um horário para a casa e um por
divisão, com dias úteis e férias. Enquanto der uma hora, passa à frente da hora
fixa; caso contrário aplica-se a hora fixa da divisão e depois a da casa. Uma
entidade indisponível há mais de uma hora é assinalada nas Reparações. Com um
sensor que dá data e hora (próximo alarme), um valor para o dia seguinte só se
aplica a partir da hora de deitar anterior.

Quando uma divisão com a opção acorda, o Home Assistant emite o evento
`circadian_layers_room_awake`, com `room`, `area_id`, `at` (hora) e `cause`
(motion ou max_delay).

## Instalação

1. No HACS, abra o menu (⋮) > **Repositórios personalizados**.
2. Adicione `https://github.com/lunarok/ha-circadian-layers` com o tipo
   **Integração**.
3. Procure **Circadian Layers**, transfira-a e reinicie o Home Assistant.

## Configuração

Tudo é feito na interface, sem YAML.

1. **Definições > Dispositivos e serviços > Adicionar integração > Circadian
   Layers.** Introduza as definições da casa: hora de deitar, hora de acordar (a
   noite termina com a primeira presença detetada depois dela) e perfil
   circadiano. Pode alterá-las depois em **Configurar**.
2. **Adicione uma divisão** a partir da página da integração. Escolha uma área do
   Home Assistant e depois o seu uso, a área do pavimento e, se quiser, o seu
   próprio atraso para desligar (vazio: o da casa, 2 min por omissão). Os sensores de presença (movimento, ocupação, presença) e o sensor
   de luz encontrados na área já estão selecionados. Duas opções: **ocupante com
   maior necessidade de luz** e o que fazer **à noite sem luz de presença** (luz
   ambiente fraca ou sem luz).
3. **As luzes** são associadas automaticamente: todas as luzes da área juntam-se
   à divisão. Uma luz cujo fluxo é encontrado no dispositivo (por exemplo
   «806 lumen» num modelo Zigbee2MQTT, ou «ceiling» no nome) é usada pelas
   automatizações de imediato; uma luz oculta (LED de estado) ou com fluxo
   desconhecido é associada mas fica desativada. Verifique-as em **Alterar a
   divisão > Luzes**: ✓ = usada pelas automatizações, ✗ = deixada em paz. Para
   cada luz: **Usada pelas automatizações**, camada, fluxo em lúmens (ou os
   watts e o tipo de lâmpada, para o estimar), **lâmpada principal** da sua
   camada, **nível mínimo** e **curva de regulação**. Também é possível associar
   uma luz fora da área. Uma luz desativada nunca é ligada, nunca é comparada
   com o Adaptive Lighting e não volta a ser sugerida.

Declare um grupo de luzes ou os seus membros, nunca ambos: a integração recusa o
segundo, porque cada lâmpada receberia dois comandos.

Definições opcionais da divisão: **Ligar automaticamente a partir de / até**
(uma janela diária, que pode passar a meia-noite) e **Só quando isto estiver
ligado** (um sensor binário, auxiliar, interruptor ou agenda, por exemplo
«rotina da manhã feita»). Fora delas, a presença não liga a divisão; uma divisão
já acesa fica acesa até ficar vazia. Opção da lâmpada: **Vermelho em vez de
branco quente à noite**, para lâmpadas de cor.

**Lâmpadas sem regulação** (relé ou módulo de interruptor, modo de cor `onoff`):
só recebem ligar e desligar, nunca um brilho ou uma cor. As lâmpadas reguláveis
da sua camada são usadas primeiro; uma lâmpada liga/desliga só acende, a plena
potência, se o que falta atingir a sua **necessidade mínima** (todo o seu
fluxo por omissão): nunca dá mais luz do que a necessária; baixe-a para aceitar
algum excesso. Caso
contrário fica apagada e a sua parte passa para as outras camadas: um grande
espelho fica apagado numa noite em que é precisa pouca luz. As lâmpadas reguláveis sem
temperatura de cor nunca recebem uma cor. **Número de lâmpadas**: para um grupo
de lâmpadas idênticas, indique o fluxo de uma lâmpada e o número de lâmpadas
(contado automaticamente para um grupo de luzes do Home Assistant). Uma lâmpada
que não responde (indisponível) fica fora do plano até voltar: as outras
compensam.

**Divisões exteriores** (uso **Exterior**: jardim, terraço, fachada,
estacionamento): não seguem a curva circadiana. Um segundo formulário pede: o
que as liga (**Deteção**, **Horário**, ou **Horário e deteção**: nível reduzido
durante o horário, nível total na deteção), o **nível** (60 % do fluxo de cada
lâmpada por omissão, constante toda a noite), um **nível reduzido** aplicado
depois de uma hora opcional (por exemplo 23:00) e no horário sem deteção, uma
**temperatura de cor** fixa (2700 K por omissão, de 2200 a 3000 K) e o limiar de
escuridão. Só acendem quando está escuro: sensor de luz abaixo de 20 lx (de novo
dia acima de 50 lx) ou, sem sensor, sol abaixo de −2°. O horário vai de
**Horário a partir de** (vazio: assim que escurece) a **Horário até** (vazio:
até ser dia), seja qual for a presença ou a pausa na ausência; no fim desliga as
lâmpadas. A área e a definição noturna são ignoradas no exterior, e não há EDI
melanópica.

**Sensores de luz de recurso.** Uma divisão lê, por esta ordem: o seu sensor de
luz; o seu **sensor de luz de recurso** (por exemplo o da cozinha para a
entrada); depois a cadeia da casa definida em **Configurar > Sensores de luz de
recurso** (por exemplo a estação meteorológica, a nebulosidade e depois
`sun.sun`), exceto se a divisão desligar **Usar os sensores de recurso da
casa**. Usa-se o primeiro que responde; um sensor indisponível, desconhecido ou
calado há 30 minutos (definição da casa) é saltado até voltar a comunicar. Cada
sensor da cadeia indica como o seu valor passa a lux: lux (com fator e desvio),
irradiância em W/m² (cerca de 120 lx por W/m²), nível 0-100 % (dois pontos),
nebulosidade combinada com o sol, ou só o sol. Os sensores da cadeia medem a luz
exterior: uma divisão interior só recebe a sua **luz exterior que chega à
divisão** (2 % por omissão). Um sensor que também vê as lâmpadas de outra
divisão (emprestado, ou partilhado por várias divisões) só decide se acende:
enquanto as lâmpadas dessa divisão estão acesas, mantém-se o valor lido antes,
30 minutos no máximo, e depois usa-se a fonte seguinte. Os níveis das lâmpadas
nunca são verificados pelo sensor. O sensor **Decisão** mostra a fonte usada
(`measured_lux_source`: entidade, posição 0 para o sensor da divisão, 1 para o
seu recurso, 2 e mais para a cadeia, e se o valor está mantido),
`measured_lux_raw`, `measured_lux` e `fallback_since`. Com a cadeia vazia, nada
muda para as divisões existentes.

**Espaços abertos.** As divisões que formam um só espaço (sala, mesa, varanda)
ligam-se com **Mesmo espaço aberto que** nas definições de qualquer uma delas.
As lâmpadas de uma divisão ligada não contam como luz do dia no sensor desta
divisão: enquanto estão acesas, mantém-se o valor lido antes, como num sensor
partilhado. E enquanto uma divisão ligada está ocupada e iluminada, uma divisão
vazia e escura do mesmo espaço recebe a **Luz ao lado de uma divisão ligada
ocupada** (20 % do seu objetivo por omissão, nas lâmpadas de ambiente; 0
desliga), e apaga-se com essa divisão. O sensor **Decisão** mostra então
«Divisão ligada acesa».

**Vários cantos numa divisão.** Uma divisão pode ter várias zonas, por exemplo
uma sala com um canto de refeições e um canto de leitura, cada uma com as suas
luzes, os seus detetores e as suas definições, sem criar uma área do Home
Assistant por canto. Escolha **Adicionar uma divisão**, a mesma área, dê nome à
zona e escolha as **Luzes da zona**; indique a superfície do canto, não a da
divisão inteira. A divisão sem nome de zona é a zona principal: mantém as suas
entidades e todas as luzes que as zonas não ocuparam. Uma luz pertence a uma
única zona e mantém as suas definições quando muda de zona; uma luz ou um sensor
adicionado mais tarde à área é sugerido para a zona principal. Remover uma zona
devolve as suas luzes à zona principal.

Cada zona tem o seu próprio dispositivo, com o seu nome, na área da divisão
(`switch.living_room_dining_corner_automation`), e o cartão do painel mostra-a
como «Sala · Canto de refeições». A presença só atua na sua própria zona. Como
as zonas partilham o mesmo espaço, as luzes das outras não contam como luz do
dia no sensor de luz de uma zona: enquanto estão acesas, mantém-se o valor lido
antes, como nas divisões ligadas. Para uma luz suave nos cantos vazios ao lado
de um ocupado, ligue-os também com **Mesmo espaço aberto que**. Para mudar o
nome ou as luzes: **Alterar a divisão > Luzes da zona**.

As ações **Escolher a cena**, **Devolver as lâmpadas ao automático** e
**Recalibrar as lâmpadas** aplicam-se a todas as zonas das áreas indicadas; o
campo `zone` limita-as a algumas zonas, pelo nome (`main` para a zona
principal). Os eventos `circadian_layers_manual_control` e
`circadian_layers_room_awake` têm uma chave `zone`, vazia para a zona principal.
As Reparações avisam de uma luz de zona que saiu da área (é retirada da zona),
ou que foi eliminada, desativada ou renomeada.

Para transformar áreas separadas do Home Assistant em zonas de uma só divisão:

1. Anote as definições da divisão a juntar (detetores, níveis, ajuste dos
   detetores por período).
2. Mova os seus dispositivos para a área do Home Assistant da divisão principal.
3. Adicione uma divisão nessa área: dê nome à zona, escolha as luzes e ative
   **Mover as luzes da sua outra zona**, para que mantenham as suas definições.
   Depois introduza as definições anotadas.
4. Elimine a divisão antiga, que as Reparações assinalam agora sem nenhuma
   lâmpada ativa.

**Grupos de lâmpadas** (grupos Zigbee2MQTT, deCONZ ou Home Assistant): ver
*Redes Zigbee e grupos* em *Controlo das luzes*.

**Lâmpadas com luz de destaque** (um anel RGB à volta de um painel branco de
teto, por exemplo AwoX): uma cor acende o anel em vez do painel. A opção de
lâmpada **Só branco** só lhes envia uma temperatura de cor, limitada à mais
quente, nunca uma cor (nem vermelho à noite). Está ativada por omissão para os
fabricantes conhecidos.

**Fitas LED que não acendem ao ligar.** Alguns controladores de fita LED não
acendem quando são ligados a partir de desligado com uma transição para um
nível baixo: o Home Assistant mostra-os ligados, com o brilho certo, mas
continuam apagados. A opção de lâmpada **Ligar sem transição** envia o comando
que liga a lâmpada sem qualquer transição, também quando é ligada a partir de
uma aplicação, de um botão ou de um assistente de voz; a adaptação progressiva
e o desligar mantêm a sua. Para uma lâmpada que não acende diretamente num nível
baixo mesmo sem transição, o **nível de arranque** (vazio por omissão) acende-a
primeiro nesse nível e baixa-a para o seu alvo 1,5 s depois. Depois de ligada,
desce até ao seu nível mínimo como habitualmente.

**Sensores que só comunicam alterações.** Muitos sensores de presença só
enviam a luminosidade quando ela muda: numa divisão escura e vazia podem ficar
horas sem comunicar, apesar de funcionarem. Um sensor de luz só é considerado
parado se nem ele nem outro sensor do mesmo dispositivo (ocupação, última
comunicação…) comunicou durante o prazo. Cada divisão pode definir o seu próprio
prazo (**Sensor de luz parado após**, vazio: o da casa); 0 significa nunca
parado: só um sensor indisponível passa a divisão para os sensores de recurso.

**Ajuste dos detetores por período.** Muitos radares de presença têm um
modo, uma sensibilidade ou um atraso que convém de dia mas não de noite: um
modo «presença» deteta alguém parado no sofá, mas de noite mantém a divisão
ocupada durante horas por quem dorme ou por um animal a dormir. **Alterar a
divisão > Ajuste dos detetores por período** dá a uma entidade `select` ou
`number` (nenhuma, uma ou várias linhas) um **valor de dia** e um **valor de
noite**, por exemplo `general_model` de dia e `basic_detection` de noite. O
valor de noite é enviado quando a divisão entra na sua noite (a sua hora de
deitar, ou o modo sono), o valor de dia quando a noite acaba (primeira presença
depois da hora de acordar); cada um é reenviado uma vez 30 s depois, porque
muitos destes ajustes são só de escrita e a entidade mostra o último valor
enviado, não o do aparelho. O formulário só aceita opções do `select`, ou
números dentro dos limites do `number`. Um ajuste alterado à mão mantém-se até à
mudança seguinte. No arranque e após um reinício da integração, o valor do período atual só é
enviado se for diferente do último enviado. Uma entidade indisponível recebe o
seu valor quando volta (aviso no registo). O sensor **Decisão** mostra
`sensor_settings`: período atual e última mudança (hora e, por entidade, `ok`,
`failed` ou `waiting`). A presença continua a ser calculada com os mesmos
detetores. Atenção, a noite começa à hora de deitar: na sala, uma pessoa parada
a ver televisão depois dessa hora deixa de ser detetada num modo só de
movimento; se for preciso, dê a essa divisão uma hora de deitar mais tardia.
Com **Acordar ao primeiro movimento**, o valor de dia espera por esse movimento (ver *Noite e despertar*).

As alterações às definições, divisões ou lâmpadas aplicam-se 2 segundos após a
última gravada: a integração reinicia então uma vez e as suas entidades ficam
brevemente indisponíveis. Várias alterações seguidas provocam um só reinício.

## Entidades

Cada divisão recebe um dispositivo **Circadian Layers** colocado na sua área,
por isso o nome das entidades começa pelo da divisão.

Os interruptores da divisão são entidades de configuração: desligar toda a
área («desliga o quarto» num assistente de voz, na app ou num botão) desliga as
luzes mas deixa estes interruptores como estão.

- **Automação**: se a integração gere a divisão. Desligado, deixa todas as
  lâmpadas como estão, mesmo uma ligada à mão. Para desligar só a iluminação
  por presença, desligue antes **Ligar por movimento**.
- **Adotar ligações externas**, **Ligar por movimento** e **Acompanhamento
  circadiano**: três interruptores, ligados por predefinição, que os cenários
  podem alterar. Ver Controlo das luzes.
- **Detetor: …**: um interruptor por sensor de presença, na secção de
  configuração. Desligue-o para ignorar esse sensor, por exemplo um sensor que
  também vê o corredor.
- **Presença**: ligada enquanto um sensor deteta alguém e durante o atraso de
  desligar após a última deteção. Um sensor já desligado no arranque do Home
  Assistant não conta como presença recente.
- **Iluminância alvo**, **Temperatura de cor alvo**, **EDI melanópica** e
  **Lúmens pedidos**: o que a divisão deve receber agora.
- **Lúmens em falta** (diagnóstico): a luz que as lâmpadas não conseguem dar.
  Acima de zero, as lâmpadas são fracas demais para o objetivo.
- **Decisão**: porque é que a divisão está iluminada ou não. Os atributos dão o
  nível medido, o limiar, a potência prevista de cada lâmpada e como é
  controlada (`kind`: onoff, brightness, color_temp ou color), as lâmpadas que
  não respondem (`unavailable_lamps`) e, quando não é permitido, o que o impede
  (`not_allowed_by`: allow_entity ou schedule).
- **Fase circadiana** (diagnóstico): a fase da divisão, com a sua hora de deitar
  (`bedtime`), a sua hora de acordar (`wake_time`) e `wake_pending` (verdadeiro
  entre a hora de acordar e o primeiro movimento).
- **Cena**: normal, limpeza (todas as lâmpadas no máximo), cinema (luz ambiente
  fraca), sono (iluminação noturna) ou trabalho (nível de dia mantido à noite,
  mais luz de tarefa).
- **Intensidade** (10 a 200 %, 100 % por predefinição): ajusta logo os alvos
  da divisão, sem reiniciar a integração, para cenários (convidados, dor de
  cabeça) ou um regulador. O teto circadiano continua a aplicar-se à noite.
- **Adaptação** (configuração): brilho e cor (predefinição), só brilho ou só
  cor. A parte deixada de fora nunca é enviada, e alterá-la à mão não é
  controlo manual.

Só o seletor **Cena** e a **Intensidade** são entidades normais. Os sensores (alvos, lúmens,
presença, decisão) são entidades de diagnóstico e os interruptores entidades de
configuração: o Home Assistant deixa-os fora dos cartões de área e dos painéis
gerados, enquanto automatizações, scripts e a página do dispositivo os usam
como sempre.

Entidades da casa: **Modo de sono** (noite em todo o lado), **Pausa na ausência** e
**Fase circadiana**, cujos atributos dão as horas até deitar, a elevação do sol
e a parte de cada camada.

Os valores são arredondados (1 lx, ou 0,1 lx para uma EDI melanópica
abaixo de 10 lx; 10 K; 10 lm) e só são publicados quando mudam
pelo menos 2 % (pelo menos uma vez a cada 15 minutos), para limitar o tamanho do
histórico. As lâmpadas seguem sempre o cálculo exato. Os atributos detalhados de
**Decisão** (nível medido, limiar, lâmpadas) e de **Fase circadiana** (horas até
deitar, sol, parte de cada camada) mostram apenas o estado atual: não são
guardados no histórico e podem ter até um minuto de atraso. O estado em si é
sempre publicado de imediato.

Sem sensor de luz, a divisão é considerada escura sempre que há alguém.

**Sensor de luz que não dá lux.** Pode escolher qualquer sensor numérico,
incluindo a «luminância» de sensores de presença como o Tuya TS0601, que usam
unidades próprias e indicam bem mais do que zero às escuras. Calibre-o em
**Alterar a divisão > Calibrar o sensor de luz**: o assistente apaga as luzes da
divisão, depois acende-as a 40 % e a 100 %, espera que o sensor estabilize e
mostra o seu valor de cada vez. Introduza o valor de um luxímetro junto ao
sensor (basta uma app do telemóvel), ou deixe o campo vazio: sem nenhum valor de
luxímetro, só é retirado o fundo medido às escuras. O ecrã de resultado mostra a
correção `lux = (valor − desvio) × fator` e a sua linearidade (R²; abaixo de
0,95 o sensor não é linear e a correção é aproximada) antes de guardar. Faça-o
à noite ou com as persianas fechadas; as luzes voltam ao estado anterior. O
sensor **Decisão** mostra o valor bruto `sensor_value` e o valor corrigido
`measured_lux`. Mudar de sensor nas definições da divisão apaga a calibração.
Uma divisão que usa o sensor de outra, como sensor principal ou de recurso,
mantém a calibração feita nessa divisão, a menos que o calibre ela própria.

## Cartão para painéis

A integração inclui um cartão para os painéis. É carregado sozinho: não há
nenhum recurso a adicionar. Edite um painel, escolha **Adicionar cartão** e
depois **Circadian Layers**, ou escreva `type: custom:circadian-layers-card`
num cartão manual. Se o cartão não aparecer depois de uma instalação ou de uma
atualização, recarregue a página (na aplicação complementar: Definições >
Aplicação complementar > Depuração > Repor a cache do frontend).

O cartão mostra:

- no topo, a **Fase circadiana** e a hora de deitar, com os interruptores
  **Modo de sono** e **Pausa na ausência**;
- para cada divisão: uma lâmpada acesa quando a integração ilumina a divisão, a
  **Decisão**, um ícone de presença, a iluminância e a temperatura de cor alvo
  (com um ponto desse branco), os interruptores **Automação** e
  **Ligar por movimento**, o controlo deslizante **Intensidade** e a **Cena**.

Toque no nome de uma divisão para abrir a sua **Decisão**, com a potência
prevista de cada lâmpada, ou na fase para ver as horas até à hora de deitar e a
parte de cada camada. As etiquetas seguem o idioma do utilizador do Home
Assistant.

Opções, no YAML do cartão:

| Opção | Predefinição | Uso |
|---|---|---|
| `title` | nenhum | Título acima do cartão |
| `rooms` | todas as divisões | Ids de área ou nomes das divisões a mostrar, por esta ordem |
| `show_household` | `true` | Mostrar a fase, a hora de deitar e os interruptores da casa |

## Controlo das luzes

- **Ligar**: quando há alguém e a divisão está mais escura do que o objetivo, as
  lâmpadas acendem ao nível e cor previstos (transição de 1 segundo).
- **Acompanhar o dia**: enquanto a divisão está iluminada, as lâmpadas seguem o
  plano a cada minuto com uma transição lenta (30 segundos por omissão). Só é enviado um
  comando se a mudança for visível.
- **Manter**: depois de acesa, a divisão fica iluminada enquanto houver alguém,
  mesmo que o sensor de luz veja luz suficiente, porque vê as próprias lâmpadas.
- **Desligar**: quando a divisão fica vazia (após o atraso de desligar), durante
  a pausa na ausência ou quando não há luz prevista (à noite numa divisão sem
  luz de presença).
- **Cor**: em kelvin para as lâmpadas brancas. Abaixo do branco mais quente de
  uma lâmpada, as lâmpadas de cor recebem esse mesmo branco quente como cor; as
  lâmpadas só brancas ficam no seu branco mais quente.
- **Ligações externas**: um simples ligar, desligar ou alternar a partir de uma
  app, um assistente de voz, um botão ou um interruptor de parede é seguido
  (**Adotar ligações externas** ligado). Uma lâmpada ligada assim recebe o
  brilho e a cor da divisão e desliga-se com ela; também fica ligada numa
  divisão sem sensor de presença. Uma lâmpada desligada numa divisão iluminada
  fica desligada.
- **Controlo manual**: um comando que define um brilho, uma cor ou um efeito (ou
  qualquer comando quando **Adotar ligações externas** está desligado) deixa
  essa lâmpada em paz. Volta ao automático após o tempo definido nas definições
  da casa (**Voltar ao automático após**, 60 minutos por predefinição) ou quando
  a divisão fica vazia. Desligar o interruptor **Automação** de uma divisão deixa
  as lâmpadas como estão. Voltar a ligá-lo adota as lâmpadas ligadas entretanto
  (se **Adotar ligações externas** estiver ligado).
- **Ligar por movimento** desligado: a presença já não liga nem desliga a
  divisão. As lâmpadas já ligadas ficam ligadas e continuam a seguir o dia.
- **Acompanhamento circadiano** desligado: as lâmpadas só são ligadas e
  desligadas, sem brilho nem cor calculados.
- **Ligar pelo Home Assistant**: um simples ligar a partir de uma app, de um
  assistente de voz ou de um botão recebe o brilho e a cor da divisão antes de
  sair: a lâmpada acende logo como deve, num só comando, em vez de mostrar por
  um instante a sua última definição. Os grupos recebem assim o brilho, e a
  cor logo a seguir.
- **O que uma alteração à mão assume**: só o que mudou (definição da casa
  **Uma alteração à mão assume**). Uma lâmpada regulada à mão continua a seguir
  a cor da divisão; uma lâmpada com outra cor mantém a sua parte do brilho e
  apaga-se com a divisão. Escolha **A lâmpada inteira** para deixar toda a
  lâmpada, como antes.
- **As alterações feitas fora do Home Assistant** (regulador, app do
  fabricante) numa lâmpada acesa também contam como controlo manual, depois de
  terminada a transição da lâmpada. Uma lâmpada que indica a mesma cor noutro
  modo (uma temperatura de cor lida como xy) não é tomada por uma alteração.
- **O modo de sono** devolve ao automático as lâmpadas alteradas à mão:
  seguem a noite.
- **Uma lâmpada que volta a acender sozinha** depois de indisponível (falha de
  energia, perda de rede) é apagada numa divisão iluminada por presença quando
  nada lá pede luz; numa divisão iluminada, ou se estava adotada, recebe a luz
  da divisão.

Serviços:

- **Iniciar a hora de deitar** (`circadian_layers.bedtime`): modo de sono agora ou
  a uma hora dada. O modo de sono termina sozinho com a primeira presença após a
  hora de acordar.
- **Devolver as lâmpadas ao automático** (`circadian_layers.reset_manual`): para
  algumas áreas ou para todas as divisões.
- **Escolher a cena** (`circadian_layers.set_scene`): coloca as divisões de
  várias áreas na mesma cena de uma só vez, por exemplo `cinema` para a sala e a
  mesa em conjunto. `normal` volta ao funcionamento habitual.
- **Deixar lâmpadas ao utilizador** (`circadian_layers.set_manual`): põe
  lâmpadas (ou só o seu brilho ou a sua cor) em controlo manual, como se
  tivessem sido alteradas à mão, ou devolve-as ao automático com **Manual**
  desligado.
- **Recalibrar as lâmpadas** (`circadian_layers.recalibrate`): mede o que
  cada lâmpada das divisões acrescenta ao sensor de luz próprio da divisão.
  Todas as lâmpadas apagam, depois cada uma sozinha passa um momento à potência
  máxima, e voltam a ficar como estavam. De preferência depois de escurecer. A
  compensação da luz do dia pode então começar de imediato. Com **Esquecer**,
  as divisões esquecem antes o que aprenderam.

Quando uma lâmpada passa a controlo manual, o Home Assistant emite o evento
`circadian_layers_manual_control`, com `entity_id`, `room`, `area_id` e `parts`
(brightness, color), para as automatizações.

**Hora de deitar que muda todos os dias.** A hora de deitar guia o fim do dia
(luz reduzida nas 3 horas anteriores) e o início da noite. Nas definições da
casa, **Hora de deitar a partir de uma entidade** aceita um `input_datetime` ou
um sensor de hora (por exemplo uma hora de oração mais 30 minutos, ou o
despertador do telemóvel): enquanto der uma hora, substitui a hora fixa, e o
sensor **Fase circadiana** mostra a hora usada. O serviço **Iniciar a hora de
deitar** é diferente: não muda a hora de deitar, liga o modo de sono (noite em
todo o lado) agora ou à hora indicada, por uma noite.

### Compensação da luz do dia

Desligada por predefinição. Em **Configurar > Compensação da luz do dia (ciclo
fechado)**, ligue-a para a casa e ajuste o **atraso para as nuvens** (5 min por
predefinição). Uma divisão pode ligá-la ou desligá-la para si nas suas
definições (vazio: a definição da casa).

Quando está ligada, as lâmpadas de uma divisão acesa só dão o que a luz do dia
não dá: sobem assim que a luz do dia baixa, e só descem quando a luz do dia se
manteve mais alta durante o atraso para as nuvens, para que uma nuvem que passa
não as faça oscilar. Enquanto a divisão está acesa nunca descem abaixo de 10 %
do objetivo. A noite e as cenas Cinema, Limpeza e Dormir não são compensadas.

Usa apenas o sensor de luz **próprio** da divisão. Um sensor emprestado de outra
divisão, ou a cadeia de recurso, continua a servir só para decidir quando
acender.

Antes de começar, a divisão aprende o que cada uma das suas lâmpadas acrescenta
ao sensor. Depois de o céu escurecer, cada leitura estável (lâmpadas sem
alterações há 90 segundos) é uma amostra; a compensação começa após 3 leituras
com potências de lâmpadas diferentes, normalmente ao fim de algumas noites,
ou de imediato com o serviço **Recalibrar as lâmpadas**. O
sensor de diagnóstico da divisão mostra `daylight_compensation` (off,
no_own_sensor, learning ou active), `daylight_lux` (a luz do dia que as lâmpadas
não têm de dar) e, para cada lâmpada, `sensor_lux_per_1000_lm`.

### Redes Zigbee e grupos

Um comando a um **grupo** Zigbee (Zigbee2MQTT, deCONZ) é um broadcast:
percorre toda a rede, e o coordenador Zigbee só mantém alguns broadcasts em
curso, cada um durante vários segundos. Demasiados de uma vez (vários grupos
adaptados no mesmo segundo, brilho e cor enviados juntos) e o coordenador
perde alguns: o Zigbee2MQTT regista então erros `dataRequestExt` e algumas
lâmpadas saltam um passo.

O Circadian Layers ritma os seus comandos:

- os grupos são reconhecidos pela lista de membros (`group_entities`,
  `entity_id`) ou pelo modelo do dispositivo («Group» no Zigbee2MQTT); a opção
  de lâmpada **Grupo de lâmpadas** força a escolha num sentido ou noutro;
- um grupo recebe o brilho e depois a cor, passada metade da transição, e só a
  propriedade que muda de forma visível (5/255 no brilho, 100 K na cor);
- todos os comandos da casa passam por uma única fila: pelo menos 300 ms entre
  dois comandos, no máximo 4 comandos de grupo por 10 segundos, acender e
  apagar primeiro;
- a adaptação gradual de cada divisão é desfasada por um tempo fixo (0 a
  45 s), para que as divisões não enviem no mesmo segundo; uma lâmpada ainda
  em transição não recebe nada de novo, salvo se a decisão mudar (acender,
  apagar, cena, modo de sono).

Definições, em **Configurar > Comandos às lâmpadas**: transição de adaptação
(30 s; 30 a 45 s convêm aos grupos), atraso adicional entre brilho e cor
(0 ms), intervalo mínimo entre dois comandos (300 ms) e comandos de grupo por
10 segundos (4). Se os erros persistirem, alongue a transição, baixe o
orçamento de grupos ou controle as lâmpadas uma a uma em vez do grupo (cada
comando chega então a uma só lâmpada, sem broadcast). Os diagnósticos da
integração (**Transferir diagnósticos**) mostram os comandos enviados,
retidos, substituídos e recusados, e a maior rajada em 10 segundos.

Há lá mais duas definições: **Completar os comandos de ligar** (ligado por
predefinição, ver Controlo das luzes) e **Detetar alterações feitas fora do
Home Assistant** (ligado por predefinição). Desligue a segunda se uma lâmpada
indicar valores por si só e passar por engano a controlo manual. O diagnóstico
também lista cada lâmpada: o que indica, o que lhe foi pedido por último e se
está manual ou adotada.

## Valores predefinidos

Iluminância horizontal média, em lux.

| Divisão | Dia | Fim do dia | Noite |
|---|---|---|---|
| Corredor ou patamar | 100 | 40 | 3 |
| Escada | 100 | 60 | 5 |
| Sala de estar | 150 | 60 | 3 |
| Cozinha | 300 | 100 | 5 |
| Quarto | 100 | 25 | 1 |
| Escritório | 300 | 150 | desligado |
| Casa de banho | 200 | 80 | 3 |

## Resolução de problemas

O sensor **Decisão** indica o motivo da última decisão: automação desligada, ligar por movimento desligado, não
permitido agora, em pausa por ausência, ninguém presente, sem luz prevista, luz
suficiente, sol suficientemente alto ou luz necessária. O sensor **lúmens em
falta** mostra quando as lâmpadas de uma divisão não são potentes o suficiente
para o seu objetivo.

As divisões exteriores acrescentam dois motivos: dia lá fora e fora do horário.

Um reinício do Home Assistant mantém tudo: interruptores, cenas, lâmpadas em
manual ou adotadas, divisões acesas, modo de sono e uma hora de deitar agendada.

**Reparações** (Definições > Reparações) avisa quando uma lâmpada também está no
Adaptive Lighting (os dois disputá-la-iam) e sugere luzes ou sensores
adicionados à área de uma divisão que ainda não estão configurados. Uma sugestão
ignorada só volta se a lista mudar. Um conflito desaparece assim que a luz é
retirada do Adaptive Lighting, e as entidades ocultas (LED de estado, por
exemplo) nunca são sugeridas.

Também assinala as definições de que as automatizações precisam: uma lâmpada
sem potência, uma divisão sem lâmpada ativa ou sem sensor de presença, um sensor
de luz que não dá lux ou nunca desce perto de 0 em 24 horas (precisa de
calibração), um sensor de luz indisponível há mais de uma hora, uma lâmpada
indisponível há mais de 24 horas e uma entidade de hora de deitar ou de acordar que
já não existe ou não dá nenhuma hora (as entidades de hora têm 5 minutos após o
arranque do Home Assistant antes de serem assinaladas como não encontradas). Cada aviso desaparece sozinho depois de corrigido; ignore os que
descrevem o que pretende (uma divisão de propósito sem sensor de presença, por
exemplo).

**Luz medida com as lâmpadas desligadas, ou lâmpada ligada sem efeito.**
Quando uma divisão tem o seu próprio sensor de luz e a integração aprendeu o que
cada lâmpada lhe acrescenta (ver *Compensação da luz do dia*), compara, com o
céu já escuro, a luz medida com a que as lâmpadas deveriam dar. Se a divisão
está vazia, todas as lâmpadas indicam que estão desligadas e o sensor continua a
medir bastante mais do que a luz vista antes (mais de 3 vezes e mais de 20 lx,
durante pelo menos 2 minutos), uma lâmpada de um grupo pode ter falhado o
desligar: este é reenviado a todas as lâmpadas da divisão, no máximo duas
vezes, com alguns minutos de intervalo. Se a luz continuar, as Reparações
mostram **Luz medida com todas as lâmpadas desligadas**, e nada mais é enviado
até a divisão voltar a acender. Depois de um acender a partir do escuro, uma
subida muito inferior à esperada mostra **Lâmpada ligada sem efeito
mensurável** (experimente **Ligar sem transição** nessa lâmpada). Nenhuma
verificação é feita de dia, com um sensor emprestado ou da casa, enquanto uma
lâmpada da área que a divisão não controla estiver acesa, nem enquanto uma
divisão ligada ou outra divisão que ilumine o sensor estiver acesa. O sensor
**Decisão** mostra `anomaly`, `anomaly_lamps`, `anomaly_details` e
`switch_off_retries`.

**Como se deteta uma lâmpada sem efeito.** Só de noite (sol mais de 6° abaixo do
horizonte). A referência é a mediana das leituras feitas com todas as lâmpadas
desligadas nos últimos 10 minutos: um pico breve do sensor não conta, uma subida
que dura conta. A leitura com as lâmpadas ligadas é a mediana de cerca de um
minuto, feita 90 segundos depois de ligar. As Reparações só mostram o aviso
depois de ligar duas vezes seguidas sem efeito, com as mesmas lâmpadas; a
primeira fica apenas no registo (nível info) e nos diagnósticos, e um acender
normal apaga tudo. O aviso indica a referência, a leitura, a subida medida e a
subida esperada: uma referência bem acima do nível habitual da divisão às
escuras aponta para o sensor e não para a lâmpada.

A definição da divisão **Verificar o efeito das lâmpadas** liga ou desliga esta
verificação. Vazia, está ligada, exceto se o sensor de luz pertencer a uma área
diferente da divisão: as lâmpadas acrescentam-lhe então demasiado pouco para a
comparação ser fiável. Desligue-a se o sensor tiver ruído. A verificação da luz
medida com as lâmpadas desligadas não é afetada.

## Referências

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 e CIE TN 015:2023 (EDI melanópica).
- IES Lighting Handbook, 10.ª edição, e EN 12464-1:2021 (níveis de iluminância).
