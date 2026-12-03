# Circadian Layers: guia de utilização

> **Estado:** em desenvolvimento. A versão 0.1 contém apenas o motor de
> iluminação: a integração instala-se mas ainda não pode ser configurada. Este
> guia explica o funcionamento e é atualizado a cada versão.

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

Ainda não disponível. A configuração será feita inteiramente na interface, sem
YAML:

- uma entrada global: hora de deitar, hora de acordar, perfil circadiano;
- um dispositivo por área do Home Assistant, ativado ao atribuir-lhe lâmpadas;
- para cada lâmpada: camada, lúmens (ou watts e tipo de lâmpada), lâmpada
  principal, nível mínimo de regulação;
- para cada divisão: uso, área, sensores de presença, sensor de luz, maior
  necessidade de luz e o que fazer à noite sem luz de presença (luz ambiente fraca
  ou sem luz).

## Entidades

Previstas para cada divisão: um interruptor **Automação**, um sensor **Presença**,
os sensores **iluminância alvo**, **temperatura de cor alvo**, **EDI melanópica**,
**lúmens pedidos** e **lúmens em falta**, um sensor **Decisão** que explica porque
a luz está acesa ou apagada, e um seletor **Cena** (normal, limpeza, cinema,
dormir, trabalho). Entidades globais: **Modo de sono**, **Pausa na ausência** e a
**fase circadiana**.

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
