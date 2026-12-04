# Circadian Layers: guia de utilização

> **Estado:** em desenvolvimento. As divisões, as lâmpadas, as entidades e o
> controlo das luzes funcionam. Os valores são provisórios e serão ajustados com
> o uso. Este guia é atualizado a cada versão.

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
| Tarefa | candeeiro de secretária, luz sob armário | conforme a divisão |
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

### Perfis circadianos

Ao fim do dia, a integração limita a luz que chega aos olhos, medida como *EDI
melanópica* (a parte da luz que influencia o sono):

| Perfil | 3 h antes de deitar | 1 h antes de deitar | Noite |
|---|---|---|---|
| Estrito | 10 lx | 10 lx | 1 lx nos quartos, 10 lx no resto |
| Moderado (predefinido) | 30 lx | 10 lx | 3 lx nos quartos, 10 lx no resto |

Com o perfil moderado, a camada Tarefa não é limitada, para continuar a ver a
superfície de trabalho. A temperatura de cor também desce: 2700 K ao fim do dia,
2200 K na última hora.

### Fases do dia

- **Noite**: da hora de deitar até à primeira presença detetada depois da hora de
  acordar (7:00 por predefinição). Sem qualquer presença, a noite termina 3 horas
  depois da hora de acordar.
- **Manhã**: depois de acordar, enquanto o sol está baixo e a subir.
- **Dia**: o resto do dia.
- **Fim do dia**: as 3 horas antes de deitar.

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
   Home Assistant e depois o seu uso, a área do pavimento e o atraso para
   desligar. Os sensores de presença (movimento, ocupação, presença) e o sensor
   de luz encontrados na área já estão selecionados. Duas opções: **ocupante com
   maior necessidade de luz** e o que fazer **à noite sem luz de presença** (luz
   ambiente fraca ou sem luz).
3. **Adicione uma lâmpada** para cada luz. Escolha a luz e depois a divisão, a
   camada e o fluxo em lúmens. Se só souber a potência, introduza os watts e o
   tipo de lâmpada: os lúmens são estimados. Os valores encontrados no
   dispositivo (por exemplo «806 lumen» num modelo Zigbee2MQTT, ou «teto» no
   nome) já estão preenchidos. Indique também se é a **lâmpada principal** da sua
   camada, o seu **nível mínimo** e a sua **curva de regulação**.

Declare um grupo de luzes ou os seus membros, nunca ambos: a integração recusa o
segundo, porque cada lâmpada receberia dois comandos.

## Entidades

Cada divisão recebe um dispositivo **Circadian Layers** colocado na sua área,
por isso o nome das entidades começa pelo da divisão.

- **Automação**: se a integração gere a divisão.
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
  nível medido, o limiar e a potência prevista de cada lâmpada.
- **Cena**: normal, limpeza (todas as lâmpadas no máximo), cinema (luz ambiente
  fraca), sono (iluminação noturna) ou trabalho (nível de dia mantido à noite,
  mais luz de tarefa). Estes efeitos são provisórios.

Entidades da casa: **Modo de sono** (noite em todo o lado), **Pausa na ausência** e
**Fase circadiana**, cujos atributos dão as horas até deitar, a elevação do sol
e a parte de cada camada.

Sem sensor de luz, a divisão é considerada escura sempre que há alguém.

## Controlo das luzes

- **Ligar**: quando há alguém e a divisão está mais escura do que o objetivo, as
  lâmpadas acendem ao nível e cor previstos (transição de 1 segundo).
- **Acompanhar o dia**: enquanto a divisão está iluminada, as lâmpadas seguem o
  plano a cada minuto com uma transição lenta (5 segundos). Só é enviado um
  comando se a mudança for visível.
- **Manter**: depois de acesa, a divisão fica iluminada enquanto houver alguém,
  mesmo que o sensor de luz veja luz suficiente, porque vê as próprias lâmpadas.
- **Desligar**: quando a divisão fica vazia (após o atraso de desligar), durante
  a pausa na ausência ou quando não há luz prevista (à noite numa divisão sem
  luz de presença).
- **Cor**: em kelvin para as lâmpadas brancas. Abaixo do branco mais quente de
  uma lâmpada, as lâmpadas de cor recebem esse mesmo branco quente como cor; as
  lâmpadas só brancas ficam no seu branco mais quente.
- **Controlo manual**: uma lâmpada alterada a partir de um painel, um assistente
  de voz, uma automação ou um interruptor de parede é deixada em paz. Volta ao
  automático após o tempo definido nas definições da casa (**Voltar ao
  automático após**, 60 minutos por predefinição) ou quando a divisão fica
  vazia. Desligar o interruptor **Automação** de uma divisão deixa as lâmpadas
  como estão.

Serviços:

- **Iniciar a hora de deitar** (`circadian_layers.bedtime`): modo de sono agora ou
  a uma hora dada. O modo de sono termina sozinho com a primeira presença após a
  hora de acordar.
- **Devolver as lâmpadas ao automático** (`circadian_layers.reset_manual`): para
  algumas áreas ou para todas as divisões.

## Valores predefinidos

Iluminância horizontal média, em lux. Estes valores são provisórios.

| Divisão | Dia | Fim do dia | Noite |
|---|---|---|---|
| Corredor ou patamar | 100 | 50 | 3 |
| Escada | 100 | 75 | 5 |
| Sala de estar | 150 | 75 | 3 |
| Cozinha | 300 | 150 | 5 |
| Quarto | 100 | 50 | 1 |
| Escritório | 300 | 150 | desligado |
| Casa de banho | 200 | 100 | 3 |

## Resolução de problemas

O sensor **Decisão** indica o motivo da última decisão: automação desligada, não
permitido agora, em pausa por ausência, ninguém presente, sem luz prevista, luz
suficiente, sol suficientemente alto ou luz necessária. O sensor **lúmens em
falta** mostra quando as lâmpadas de uma divisão não são potentes o suficiente
para o seu objetivo.

## Referências

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 e CIE TN 015:2023 (EDI melanópica).
- IES Lighting Handbook, 10.ª edição, e EN 12464-1:2021 (níveis de iluminância).
