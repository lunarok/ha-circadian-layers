# Circadian Layers: guía de uso

> **Estado:** en desarrollo. Las estancias y las lámparas ya se pueden
> configurar; las entidades y el control de las luces llegan en la próxima
> versión. Esta guía se actualiza con cada versión.

## Qué hace

Circadian Layers ilumina cada estancia **con la luz justa, en el blanco
adecuado y en el momento adecuado**. Para cada estancia calcula un objetivo de
luz que sigue al sol y a las recomendaciones sobre luz y sueño (Brown et al.,
*PLOS Biology*, 2022), y lo reparte entre las lámparas según su potencia real en
lúmenes y su capa.

## Principios

### Capas

Cada lámpara pertenece a una capa:

| Capa | Ejemplos | Cuándo domina |
|---|---|---|
| Techo | plafones, focos empotrados | sol alto |
| Ambiente | lámparas de pie y de mesa, apliques | sol bajo y por la tarde-noche |
| Tarea | lámpara de escritorio, luz bajo mueble | según la estancia |
| Noche | lucecitas de noche, tiras ámbar bajas | de noche |

De día la luz viene de arriba y por la tarde-noche baja, con transiciones
suaves. Si una estancia no tiene lámpara en una capa, otra capa asume su parte.

### Objetivos de luz por estancia

Cada estancia tiene un objetivo en lux, según su uso (pasillo, salón, cocina,
dormitorio, despacho, baño, escalera) y su superficie. La integración lo convierte
en lúmenes y los reparte entre las lámparas en proporción a su potencia, para una
luz homogénea. Una lámpara puede marcarse como *lámpara principal* de su capa:
se usa primero y las demás completan. Las lámparas nunca bajan de su nivel mínimo
de regulación, en el que muchas parpadean.

La opción **ocupante con mayor necesidad de luz** aumenta los objetivos de la
estancia un 50 %, por ejemplo para una persona con baja visión.

### Perfiles circadianos

Por la tarde-noche, la integración limita la luz que llega a los ojos, medida como
*EDI melanópica* (la parte de la luz que influye en el sueño):

| Perfil | 3 h antes de acostarse | 1 h antes de acostarse | Noche |
|---|---|---|---|
| Estricto | 10 lx | 10 lx | 1 lx en dormitorios, 10 lx en el resto |
| Moderado (por defecto) | 30 lx | 10 lx | 3 lx en dormitorios, 10 lx en el resto |

Con el perfil moderado, la capa Tarea no se limita, así que se sigue viendo la
superficie de trabajo. La temperatura de color también baja: 2700 K por la
tarde-noche y 2200 K en la última hora.

### Fases del día

- **Noche**: desde la hora de acostarse hasta la primera presencia detectada
  después de la hora de despertar (las 7:00 por defecto). Sin ninguna presencia,
  la noche termina 3 horas después de la hora de despertar.
- **Mañana**: después de despertar, mientras el sol está bajo y subiendo.
- **Día**: el resto del día.
- **Tarde-noche**: las 3 horas antes de acostarse.

## Instalación

1. En HACS, abre el menú (⋮) > **Repositorios personalizados**.
2. Añade `https://github.com/lunarok/ha-circadian-layers` con el tipo
   **Integración**.
3. Busca **Circadian Layers**, descárgala y reinicia Home Assistant.

## Configuración

Todo se hace en la interfaz, sin YAML.

1. **Ajustes > Dispositivos y servicios > Añadir integración > Circadian
   Layers.** Introduce los ajustes del hogar: hora de acostarse, hora de despertar
   (la noche termina con la primera presencia detectada después) y perfil
   circadiano. Se pueden cambiar después con **Configurar**.
2. **Añade una estancia** desde la página de la integración. Elige un área de
   Home Assistant y después su uso, su superficie y el retardo de apagado. Los
   sensores de presencia (movimiento, ocupación, presencia) y el sensor de luz
   encontrados en el área ya están seleccionados. Dos opciones: **ocupante con
   mayor necesidad de luz** y qué hacer **de noche sin luz de noche** (luz
   ambiente tenue o sin luz).
3. **Añade una lámpara** para cada luz. Elige la luz y después su estancia, su
   capa y su flujo en lúmenes. Si solo conoces la potencia, introduce los vatios
   y el tipo de lámpara: los lúmenes se estiman. Los valores encontrados en el
   dispositivo (por ejemplo «806 lumen» en un modelo de Zigbee2MQTT, o «techo»
   en el nombre) ya están rellenados. Indica también si es la **lámpara
   principal** de su capa, su **nivel mínimo** y su **curva de regulación**.

Declara un grupo de luces o sus miembros, nunca ambos: la integración rechaza el
segundo, porque cada lámpara recibiría dos órdenes.

## Entidades

Previstas para cada estancia: un interruptor **Automatización**, un sensor
**Presencia**, los sensores **iluminancia objetivo**, **temperatura de color
objetivo**, **EDI melanópica**, **lúmenes solicitados** y **lúmenes que faltan**,
un sensor **Decisión** que explica por qué la luz está encendida o apagada, y un
selector **Escena** (normal, limpieza, cine, dormir, trabajo). Entidades globales:
**Modo sueño**, **Pausa en ausencia** y la **fase circadiana**.

## Valores por defecto

Iluminancia horizontal media, en lux. Estos valores son provisionales.

| Estancia | Día | Tarde-noche | Noche |
|---|---|---|---|
| Pasillo o rellano | 100 | 50 | 3 |
| Escalera | 100 | 75 | 5 |
| Salón | 150 | 75 | 3 |
| Cocina | 300 | 150 | 5 |
| Dormitorio | 100 | 50 | 1 |
| Despacho | 300 | 150 | apagado |
| Baño | 200 | 100 | 3 |

## Solución de problemas

El sensor **Decisión** indica el motivo de la última decisión: automatización
desactivada, no permitido ahora, en pausa por ausencia, no hay nadie, sin luz
prevista, suficiente luz, sol suficientemente alto o se necesita luz. El sensor
**lúmenes que faltan** indica cuándo las lámparas de una estancia no son lo
bastante potentes para su objetivo.

## Referencias

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 y CIE TN 015:2023 (EDI melanópica).
- IES Lighting Handbook, 10.ª edición, y EN 12464-1:2021 (niveles de iluminancia).
