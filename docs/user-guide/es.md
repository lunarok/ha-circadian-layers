# Circadian Layers: guía de uso

> **Estado:** versión 1.0. Los valores por defecto siguen las referencias
> citadas abajo y el uso real; adáptalos a tu hogar con las intensidades del
> hogar, el desplazamiento de color de la noche y los ajustes de cada estancia.
> Esta guía se actualiza con cada versión.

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
| Tarea | lámpara de escritorio, luz bajo mueble | al encenderla, o en la escena Trabajo |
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

Tres intensidades, en % de los objetivos por defecto, fijan la cantidad de
luz: **Intensidad de la mañana** (tras despertar, mientras el sol sigue bajo; se
funde con la del día antes de que termine la mañana), **Intensidad del día** e
**Intensidad de la noche**. Son ajustes del hogar (opciones de la integración,
100 % por defecto) y pueden superar el 100 % para más luz. Cada estancia puede
sustituir cualquiera de ellas por su propio valor en sus ajustes; deje vacío el
campo de la estancia para usar el del hogar. Por la noche sigue aplicándose el
techo circadiano, así que una intensidad de la noche alta puede recortarse.

Las opciones de la integración también tienen un **Desplazamiento de color de la
noche** en kelvin: desplaza los techos de color de la noche y el color nocturno
de todas las estancias; −300 K hace todas las noches más cálidas.

El **Blanco más frío** (opcional, en las opciones de la integración) limita la
temperatura de color de todas las estancias, por ejemplo a 4000 K si 5000 K a
mediodía le parece demasiado frío; una estancia puede tener el suyo en sus
ajustes. Vacío: sin límite.

Una estancia también puede tener su propia **hora de dormir** (opcional, por
ejemplo un dormitorio infantil). Si está indicada, la noche, el color y el modo
nocturno de la estancia la siguen; si no, la estancia sigue la hora de dormir
del hogar. El modo sueño, la fase del hogar y el servicio de hora de dormir
siguen siendo comunes a todo el hogar.

El objetivo sigue el día. Empieza a bajar con la puesta de sol (al 70 % del
camino hacia el valor de la noche al final del crepúsculo) y alcanza el valor de la
noche 1 hora antes de acostarse. Por la noche la luz baja: cuando las lámparas
de ambiente están a plena potencia, el techo compensa cada vez menos, y nada en
la última hora antes de acostarse; la estancia queda entonces menos iluminada en
lugar de iluminada desde arriba.

### Perfiles circadianos

Por la tarde-noche, la integración limita la luz que llega a los ojos, medida como
*EDI melanópica* (la parte de la luz que influye en el sueño):

| Perfil | 3 h antes de acostarse | 1 h antes de acostarse | Noche |
|---|---|---|---|
| Estricto | 10 lx | 10 lx | 1 lx en dormitorios, 10 lx en el resto |
| Moderado (por defecto) | 30 lx | 10 lx | 3 lx en dormitorios, 10 lx en el resto |

Con el perfil moderado, la capa Tarea no se limita, así que se sigue viendo la
superficie de trabajo. La temperatura de color también baja: como máximo
2400 K 3 horas antes de acostarse y 2200 K desde una hora antes. Cuando el
cielo ya está oscuro, sigue al sol hasta 2200 K.

La presencia nunca enciende las lámparas de Tarea: una lámpara de escritorio
solo se enciende cuando alguien la enciende (entonces sigue el brillo y el color
de la estancia y se apaga con ella), o en las escenas Trabajo y Limpieza.

Una excepción: en una estancia con lámparas de Techo y de Tarea pero sin
lámpara de Ambiente, las lámparas de Tarea sustituyen por la tarde-noche a las de
Ambiente que faltan. La presencia también las enciende entonces, con suavidad:
nada antes de la tarde-noche, luego una parte cada vez mayor de la luz a medida
que se acerca la hora de dormir, mientras el techo se apaga poco a poco (por
ejemplo, las luces bajo los muebles que toman el relevo de los focos de una
cocina). Hacen lo mismo con la luz tenue de una estancia vinculada y por la
noche sin luz nocturna. Esta luz sigue bajo el límite de la tarde-noche, incluso con
el perfil moderado. En el sensor de decisión de la estancia, `share_from`
indica para cada lámpara la parte de la luz que lleva por una capa que falta en
la estancia (por ejemplo `ambient: 0.4`).

Un tercer perfil, **Personalizado**, usa sus propios valores: el límite de luz
3 horas y 1 hora antes de dormir, el blanco más frío en esos dos momentos, los
límites nocturnos (dormitorios y otras estancias), el color nocturno y si las
lámparas de tarea quedan exentas. Elíjalo en los ajustes del hogar; sus valores
se piden en la página siguiente y parten de los del perfil moderado. Una estancia
puede usar otro perfil que el del hogar en sus ajustes (vacío: el del hogar).

### Fases del día

- **Noche**: desde la hora de acostarse hasta la primera presencia detectada
  después de la hora de despertar (las 7:00 por defecto). Sin ninguna presencia,
  la noche termina 3 horas después de la hora de despertar.
- **Mañana**: después de despertar, mientras el sol está bajo y subiendo.
- **Día**: el resto del día.
- **Tarde-noche**: las 3 horas antes de acostarse.

### Noche y despertar

El hogar tiene una hora de acostarse y una hora de despertar. Una estancia puede
tener las suyas (**Hora de dormir de la estancia**, **Hora de despertar de la
estancia**), fijas o leídas de una entidad; un campo vacío sigue al hogar. La luz
de la estancia, el ajuste de sus detectores según el periodo y la opción
siguiente usan las horas de la estancia.

**Despertar con el primer movimiento** (opción de la estancia, desactivada por
defecto) conviene a los dormitorios. Sin ella, un radar de presencia vuelve a su
modo de día en cuanto termina la noche, ve a la persona que aún duerme y enciende
la estancia. Con ella, a partir de la hora de despertar:

- la estancia sale de la noche para sus objetivos de luz como siempre, pero sus
  detectores conservan el valor de noche y una presencia no la enciende
  (**Decisión** muestra *Esperando el primer movimiento*);
- la primera detección **nueva** despierta la estancia: se envían los valores de
  día y la presencia vuelve a encender. Una detección ya en curso a la hora de
  despertar no cuenta. Quien se da la vuelta dormido sí cuenta: dé al radar un
  modo o una sensibilidad de noche que ignore los movimientos pequeños;
- sin ningún movimiento, la estancia se despierta de todos modos tras el
  **Retardo máximo sin movimiento** (3 horas por defecto);
- una estancia ya encendida a la hora de despertar conserva su luz de noche hasta
  entonces.

La opción también funciona sin ajuste de los detectores según el periodo: la
estancia solo espera entonces una nueva detección. Las lámparas encendidas a mano
funcionan como siempre. Un reinicio durante la espera no despierta la estancia.

**Horas dadas por un horario.** Cada hora de acostarse o de despertar acepta un
`input_datetime` o un sensor de hora, por ejemplo un horario para el hogar y uno
por estancia, con días laborables y vacaciones. Mientras dé una hora, va antes
que la fija; si no, se aplica la hora fija de la estancia y después la del hogar.
Una entidad no disponible desde hace más de una hora se señala en Reparaciones.
Con un sensor que da fecha y hora (próxima alarma), un valor para el día siguiente
solo se aplica a partir de la hora de acostarse anterior.

Cuando una estancia con la opción se despierta, Home Assistant emite el evento
`circadian_layers_room_awake`, con `room`, `area_id`, `at` (hora) y `cause`
(motion o max_delay).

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
   Home Assistant y después su uso, su superficie y, si se desea, su propio retardo de apagado (vacío: el del
   hogar, 2 min por defecto). Los
   sensores de presencia (movimiento, ocupación, presencia) y el sensor de luz
   encontrados en el área ya están seleccionados. Dos opciones: **ocupante con
   mayor necesidad de luz** y qué hacer **de noche sin luz de noche** (luz
   ambiente tenue o sin luz).
3. **Las luces** se asocian automáticamente: todas las luces del área se unen
   a la estancia. Una luz cuyo flujo se encuentra en el dispositivo (por ejemplo
   «806 lumen» en un modelo de Zigbee2MQTT, o «ceiling» en el nombre) se usa en
   las automatizaciones de inmediato; una luz oculta (LED de estado) o con flujo
   desconocido se asocia pero queda desactivada. Revísalas en **Cambiar la
   estancia > Luces**: ✓ = usada por las automatizaciones, ✗ = se deja en paz.
   Para cada luz: **Usada por las automatizaciones**, capa, flujo en lúmenes (o
   los vatios y el tipo de lámpara, para estimarlo), **lámpara principal** de
   su capa, **nivel mínimo** y **curva de atenuación**. También se puede asociar
   una luz fuera del área. Una luz desactivada nunca se enciende, nunca se
   compara con Adaptive Lighting y no se vuelve a sugerir.

Declara un grupo de luces o sus miembros, nunca ambos: la integración rechaza el
segundo, porque cada lámpara recibiría dos órdenes.

Ajustes opcionales de la estancia: **Encendido automático desde / hasta** (una
franja diaria, que puede pasar la medianoche) y **Solo cuando esto esté activo**
(un sensor binario, ayudante, interruptor o programa, por ejemplo «rutina de la
mañana hecha»). Fuera de ellos, la presencia no enciende la estancia; una
estancia ya encendida sigue así hasta que se vacía. Opción de lámpara: **Rojo en
lugar de blanco cálido por la noche**, para lámparas de color.

**Lámparas sin regulación** (relé o módulo de interruptor, modo de color
`onoff`): solo reciben encender y apagar, nunca un brillo ni un color. Las
lámparas regulables de su capa se usan primero; una lámpara de
encendido/apagado solo se enciende, a plena potencia, si lo que falta alcanza su
**necesidad mínima** (todo su flujo por defecto): nunca da más luz de la
necesaria; bájala para aceptar algo de exceso. Si no, se queda apagada y su parte pasa a las demás capas:
un gran espejo se queda apagado una noche en la que hace falta poca luz. Las lámparas
regulables sin temperatura de color nunca reciben un color. **Número de
lámparas**: para un grupo de lámparas idénticas, introduce el flujo de una
lámpara y el número de lámparas (se cuenta solo para un grupo de luces de Home
Assistant). Una lámpara que no responde (no disponible) queda fuera del plan
hasta que vuelve: las demás compensan.

**Estancias exteriores** (uso **Exterior**: jardín, terraza, fachada,
aparcamiento): no siguen la curva circadiana. Un segundo formulario pide: qué
las enciende (**Detección**, **Franja horaria**, o **Franja y detección**: nivel
reducido durante la franja, nivel completo al detectar), el **nivel** (60 % del
flujo de cada lámpara por defecto, constante toda la noche), un **nivel
reducido** aplicado después de una hora opcional (por ejemplo 23:00) y en la
franja sin detección, una **temperatura de color** fija (2700 K por defecto, de
2200 a 3000 K) y el umbral de oscuridad. Solo se encienden cuando está oscuro:
sensor de luz por debajo de 20 lx (de nuevo de día por encima de 50 lx) o, sin
sensor, sol por debajo de −2°. La franja va de **Franja desde** (vacío: en
cuanto oscurece) a **Franja hasta** (vacío: hasta que se hace de día), sea cual
sea la presencia o la pausa en ausencia; al terminar apaga las lámparas. La
superficie y el ajuste nocturno se ignoran fuera, y no hay EDI melanópica.

**Sensores de luz de respaldo.** Una estancia lee, en este orden: su propio
sensor de luz; su **sensor de luz de respaldo** (por ejemplo el de la cocina
para la entrada); y luego la cadena del hogar definida en **Configurar >
Sensores de luz de respaldo** (por ejemplo la estación meteorológica, la
nubosidad y luego `sun.sun`), salvo que la estancia desactive **Usar los
sensores de respaldo del hogar**. Se usa el primero que responde; un sensor no
disponible, desconocido o mudo desde hace 30 minutos (ajuste del hogar) se salta
hasta que vuelva a informar. Cada sensor de la cadena indica cómo su valor se
convierte en lux: lux (con factor y desplazamiento), irradiancia en W/m² (unos
120 lx por W/m²), nivel 0-100 % (dos puntos), nubosidad combinada con el sol, o
solo el sol. Los sensores de la cadena miden la luz exterior: una estancia
interior solo recibe su **luz exterior que llega a la estancia** (2 % por
defecto). Un sensor que también ve las lámparas de otra estancia (prestado, o
compartido por varias estancias) solo decide si encender: mientras las lámparas
de esa estancia están encendidas, se conserva el valor leído antes, 30 minutos
como máximo, y luego se usa la fuente siguiente. Los niveles de las lámparas
nunca se comprueban con el sensor. El sensor **Decisión** muestra la fuente
usada (`measured_lux_source`: entidad, rango 0 para el sensor de la estancia, 1
para su respaldo, 2 y más para la cadena, y si el valor se conserva),
`measured_lux_raw`, `measured_lux` y `fallback_since`. Con la cadena vacía, nada
cambia para las estancias existentes.

**Espacios abiertos.** Las estancias que forman un solo espacio (salón, mesa,
porche) se vinculan con **Mismo espacio abierto que** en los ajustes de
cualquiera de ellas. Las lámparas de una estancia vinculada no cuentan como luz
del día en el sensor de esta estancia: mientras están encendidas, se conserva el
valor leído antes, como con un sensor compartido. Y mientras una estancia
vinculada está ocupada e iluminada, una estancia vacía y oscura del mismo
espacio recibe la **Luz junto a una estancia vinculada ocupada** (20 % de su
objetivo por defecto, en sus lámparas de ambiente; 0 la desactiva), y se apaga
con esa estancia. El sensor **Decisión** muestra entonces «Estancia vinculada
encendida».

**Varios rincones en una estancia.** Una estancia puede tener varias zonas, por
ejemplo un salón con un rincón comedor y un rincón de lectura, cada una con sus
luces, sus detectores y sus ajustes, sin crear un área de Home Assistant por
rincón. Elige **Añadir una estancia**, la misma área, ponle nombre a la zona y
elige las **Luces de la zona**; indica la superficie del rincón, no la de toda
la estancia. La estancia sin nombre de zona es la zona principal: conserva sus
entidades y todas las luces que las zonas no han tomado. Una luz pertenece a una
sola zona y conserva sus ajustes al cambiar de zona; una luz o un sensor añadido
más tarde al área se sugiere para la zona principal. Al eliminar una zona, sus
luces vuelven a la zona principal.

Cada zona tiene su propio dispositivo, con su nombre, en el área de la estancia
(`switch.living_room_dining_corner_automation`), y la tarjeta del panel la
muestra como «Salón · Rincón comedor». La presencia solo actúa en su propia
zona. Como las zonas comparten el mismo espacio, las luces de las demás no
cuentan como luz del día en el sensor de luz de una zona: mientras están
encendidas, se conserva el valor leído antes, como en las estancias vinculadas.
Para una luz suave en los rincones vacíos junto a uno ocupado, vincúlalos
también con **Mismo espacio abierto que**. Para cambiar el nombre o las luces:
**Modificar la estancia > Luces de la zona**.

Las acciones **Elegir la escena**, **Devolver las lámparas al automático** y
**Recalibrar las lámparas** se aplican a todas las zonas de las áreas indicadas;
su campo `zone` las limita a algunas zonas, por su nombre (`main` para la zona
principal). Los eventos `circadian_layers_manual_control` y
`circadian_layers_room_awake` tienen una clave `zone`, vacía para la zona
principal. Las Reparaciones avisan de una luz de zona que ha salido del área (se
quita de la zona), o que se ha eliminado, desactivado o renombrado.

Para convertir áreas separadas de Home Assistant en zonas de una sola estancia:

1. Anota los ajustes de la estancia que quieres fusionar (detectores, niveles,
   ajuste de los detectores según el periodo).
2. Mueve sus dispositivos al área de Home Assistant de la estancia principal.
3. Añade una estancia en esa área: ponle nombre a la zona, elige las luces y
   activa **Mover las luces desde su otra zona**, para que conserven sus
   ajustes. Después, introduce los ajustes anotados.
4. Elimina la estancia antigua, que las Reparaciones señalan ahora sin ninguna
   lámpara activa.

**Grupos de lámparas** (grupos de Zigbee2MQTT, deCONZ o Home Assistant): ver
*Redes Zigbee y grupos* en *Control de las luces*.

**Lámparas con luz de acento** (un anillo RGB alrededor de un panel blanco de
techo, por ejemplo AwoX): un color enciende el anillo en lugar del panel. La
opción de lámpara **Solo blanco** solo les envía una temperatura de color,
limitada a la más cálida, nunca un color (ni rojo de noche). Está activada por
defecto para los fabricantes conocidos.

**Tiras LED que no se encienden.** Algunos controladores de tira LED no se
encienden cuando se encienden desde apagado con una transición hacia un nivel
bajo: Home Assistant los muestra encendidos, con el brillo correcto, pero siguen
apagados. La opción de lámpara **Encender sin transición** envía la orden que
enciende la lámpara sin ninguna transición, también cuando se enciende desde una
aplicación, un botón o un asistente de voz; la adaptación progresiva y el
apagado conservan la suya. Para una lámpara que no se enciende directamente a
un nivel bajo ni siquiera sin transición, el **nivel de arranque** (vacío por
defecto) la enciende primero a ese nivel y la baja a su objetivo 1,5 s después.
Una vez encendida, baja hasta su nivel mínimo como siempre.

**Sensores que solo informan de cambios.** Muchos sensores de presencia solo
envían su luminosidad cuando cambia: en una estancia oscura y vacía pueden
pasar horas sin informar aunque funcionen. Un sensor de luz solo se considera
congelado si ni él ni otro sensor del mismo dispositivo (ocupación, última vez
visto…) ha informado durante el plazo. Cada estancia puede fijar su propio plazo
(**Sensor de luz congelado tras**, vacío: el del hogar); 0 significa nunca
congelado: solo un sensor no disponible pasa la estancia a sus sensores de
respaldo.

**Ajuste de los detectores según el periodo.** Muchos radares de presencia
tienen un modo, una sensibilidad o un retardo que conviene de día pero no de
noche: un modo «presencia» detecta a alguien quieto en el sofá, pero de noche
mantiene la estancia ocupada durante horas por una persona o una mascota
dormida. **Cambiar la estancia > Ajuste de los detectores según el periodo** da
a una entidad `select` o `number` (ninguna, una o varias líneas) un **valor de
día** y un **valor de noche**, por ejemplo `general_model` de día y
`basic_detection` de noche. El valor de noche se envía cuando la estancia entra
en su noche (su hora de acostarse, o el modo sueño), el valor de día cuando
termina la noche (primera presencia después de la hora de despertar); cada uno
se reenvía una vez 30 s después, porque muchos de estos ajustes son de solo
escritura y la entidad muestra el último valor enviado, no el del aparato. El
formulario solo acepta opciones del `select`, o números dentro de los límites
del `number`. Un ajuste cambiado a mano se mantiene hasta el siguiente cambio de
periodo. Al arrancar y tras un reinicio de la integración, el valor del periodo
actual solo se envía si difiere del último enviado. Una entidad no disponible
recibe su valor cuando vuelve (aviso en el registro). El sensor **Decisión**
muestra `sensor_settings`: periodo actual y último cambio (hora y, por entidad,
`ok`, `failed` o `waiting`). La presencia se sigue calculando con los mismos
detectores. Atención, la noche empieza a la hora de acostarse: en el salón, una
persona quieta viendo la televisión después de esa hora ya no se detecta en un
modo de solo movimiento; si hace falta, dé a esa estancia una hora de acostarse
más tardía.
Con **Despertar con el primer movimiento**, el valor de día espera ese movimiento (véase *Noche y despertar*).

Los cambios en los ajustes, las estancias o las lámparas se aplican 2 segundos
después del último guardado: la integración se reinicia entonces una vez y sus
entidades quedan brevemente no disponibles. Varios cambios seguidos provocan
un solo reinicio.

## Entidades

Cada estancia recibe un dispositivo **Circadian Layers** colocado en su área,
así que el nombre de las entidades empieza por el de la estancia.

Los interruptores de la estancia son entidades de configuración: apagar toda
el área («apaga el dormitorio» desde un asistente de voz, la app o un botón)
apaga sus luces pero deja estos interruptores como están.

- **Automatización**: si la integración gestiona la estancia. Desactivado, deja
  todas las lámparas como están, incluso una encendida a mano. Para quitar solo
  el encendido por presencia, desactive **Encendido por movimiento**.
- **Adoptar encendidos externos**, **Encendido por movimiento** y
  **Seguimiento circadiano**: tres interruptores, activados por defecto, que los
  escenarios pueden cambiar. Ver Control de las luces.
- **Detector: …**: un interruptor por sensor de presencia, en la sección de
  configuración. Apáguelo para ignorar ese sensor, por ejemplo uno que también
  ve el pasillo.
- **Presencia**: encendida mientras un sensor detecta a alguien y durante el
  retardo de apagado tras la última detección. Un sensor ya apagado al arrancar
  Home Assistant no cuenta como presencia reciente.
- **Iluminancia objetivo**, **Temperatura de color objetivo**, **EDI
  melanópica** y **Lúmenes solicitados**: lo que la estancia debe recibir ahora.
- **Lúmenes que faltan** (diagnóstico): la luz que las lámparas no pueden dar.
  Por encima de cero, las lámparas son demasiado débiles para el objetivo.
- **Decisión**: por qué la estancia está iluminada o no. Sus atributos dan el
  nivel medido, el umbral, la potencia prevista de cada lámpara y cómo se
  controla (`kind`: onoff, brightness, color_temp o color), las lámparas que no
  responden (`unavailable_lamps`) y, cuando no está permitido, qué lo impide
  (`not_allowed_by`: allow_entity o schedule).
- **Fase circadiana** (diagnóstico): la fase de la estancia, con su hora de dormir
  (`bedtime`), su hora de despertar (`wake_time`) y `wake_pending` (verdadero entre
  la hora de despertar y el primer movimiento).
- **Escena**: normal, limpieza (todas las lámparas al máximo), cine (luz
  ambiental tenue), sueño (iluminación nocturna) o trabajo (nivel de día también
  por la tarde, más luz de tarea).
- **Intensidad** (10 a 200 %, 100 % por defecto): ajusta al momento los
  objetivos de la estancia, sin reiniciar la integración, para escenarios
  (invitados, dolor de cabeza) o un regulador. El techo circadiano sigue
  aplicándose por la noche.
- **Adaptación** (configuración): brillo y color (por defecto), solo brillo o
  solo color. La parte que queda fuera nunca se envía, y cambiarla a mano no es
  control manual.

Solo el selector **Escena** y la **Intensidad** son entidades normales. Los sensores (objetivos,
lúmenes, presencia, decisión) son entidades de diagnóstico y los interruptores
entidades de configuración: Home Assistant los deja fuera de las tarjetas de
área y de los paneles generados, mientras que automatizaciones, scripts y la
página del dispositivo los usan como siempre.

Entidades del hogar: **Modo sueño** (noche en todas partes), **Pausa en
ausencia** y **Fase circadiana**, cuyos atributos dan las horas hasta acostarse,
la elevación del sol y el reparto entre capas.

Los valores se redondean (1 lx, o 0,1 lx para una EDI melanópica
por debajo de 10 lx; 10 K; 10 lm) y solo se publican cuando cambian al
menos un 2 % (al menos una vez cada 15 minutos), para limitar el tamaño del
historial. Las lámparas siguen siempre el cálculo exacto. Los atributos
detallados de **Decisión** (nivel medido, umbral, lámparas) y de **Fase
circadiana** (horas hasta acostarse, sol, reparto entre capas) solo muestran el
estado actual: no se guardan en el historial y pueden llevar hasta un
minuto de retraso. El estado en sí se publica siempre al momento.

Sin sensor de luz, la estancia se considera oscura en cuanto hay alguien.

**Sensor de luz que no da lux.** Se puede elegir cualquier sensor numérico,
incluida la «luminancia» de sensores de presencia como el Tuya TS0601, que usan
sus propias unidades y marcan bastante más de cero a oscuras. Calíbralo desde
**Cambiar la estancia > Calibrar el sensor de luz**: el asistente apaga las luces
de la estancia, luego las enciende al 40 % y al 100 %, espera a que el sensor se
estabilice y muestra su valor cada vez. Introduce el valor de un luxómetro junto
al sensor (basta una app del móvil) o deja el campo vacío: sin ningún valor de
luxómetro, solo se resta el fondo medido a oscuras. La pantalla de resultado
muestra la corrección `lux = (valor − desplazamiento) × factor` y su linealidad
(R²; por debajo de 0,95 el sensor no es lineal y la corrección es aproximada)
antes de guardar. Hazlo por la noche o con las persianas cerradas; las luces
vuelven a su estado anterior. El sensor **Decisión** muestra el valor bruto
`sensor_value` y el valor corregido `measured_lux`. Cambiar de sensor en los
ajustes de la estancia borra su calibración. Una estancia que usa el sensor de
otra, como sensor principal o de respaldo, conserva la calibración hecha en esa
estancia salvo que lo calibre ella misma.

## Tarjeta para paneles

La integración incluye una tarjeta para los paneles. Se carga sola: no hay
ningún recurso que añadir. Edita un panel, elige **Añadir tarjeta** y luego
**Circadian Layers**, o escribe `type: custom:circadian-layers-card` en una
tarjeta manual. Si la tarjeta no aparece tras una instalación o una
actualización, recarga la página (en la aplicación complementaria: Ajustes >
Aplicación complementaria > Depuración > Restablecer la caché del frontend).

La tarjeta muestra:

- arriba, la **Fase circadiana** y la hora de acostarse, con los interruptores
  **Modo sueño** y **Pausa en ausencia**;
- para cada estancia: una bombilla encendida cuando la integración ilumina la
  estancia, la **Decisión**, un icono de presencia, la iluminancia y la
  temperatura de color objetivo (con un punto de ese blanco), los interruptores
  **Automatización** y **Encendido por movimiento**, el control deslizante
  **Intensidad** y la **Escena**.

Toca el nombre de una estancia para abrir su **Decisión**, con la potencia
prevista de cada lámpara, o la fase para ver las horas que faltan para acostarse y
la parte de cada capa. Las etiquetas siguen el idioma del usuario de Home
Assistant.

Opciones, en el YAML de la tarjeta:

| Opción | Por defecto | Uso |
|---|---|---|
| `title` | ninguno | Título encima de la tarjeta |
| `rooms` | todas las estancias | Ids de área o nombres de las estancias que se muestran, en este orden |
| `show_household` | `true` | Mostrar la fase, la hora de acostarse y los interruptores del hogar |

## Control de las luces

- **Encendido**: cuando hay alguien y la estancia está más oscura que su
  objetivo, las lámparas se encienden al nivel y color previstos (fundido de 1
  segundo).
- **Seguimiento del día**: mientras la estancia está iluminada, las lámparas
  siguen el plan cada minuto con un fundido lento (30 segundos por defecto). Solo se envía
  una orden si el cambio se ve.
- **Mantenimiento**: una vez encendida, la estancia sigue iluminada mientras haya
  alguien, aunque el sensor de luz vea luz suficiente, porque ve las propias
  lámparas.
- **Apagado**: cuando la estancia se vacía (tras el retardo de apagado), durante
  la pausa en ausencia o cuando no hay luz prevista (de noche en una estancia sin
  luz nocturna).
- **Color**: en kelvin para las lámparas blancas. Por debajo del blanco más cálido
  de una lámpara, las lámparas de color reciben ese mismo blanco cálido como
  color; las lámparas solo blancas se quedan en su blanco más cálido.
- **Encendidos externos**: un simple encendido, apagado o cambio desde una app,
  un asistente de voz, un botón o un interruptor de pared se sigue (**Adoptar
  encendidos externos** activado). Una lámpara encendida así recibe el brillo y
  el color de la estancia y se apaga con ella; también sigue encendida en una
  estancia sin sensor de presencia. Una lámpara apagada en una estancia
  iluminada sigue apagada.
- **Control manual**: una orden que fija un brillo, un color o un efecto (o
  cualquier orden cuando **Adoptar encendidos externos** está desactivado) deja
  esa lámpara en paz. Vuelve al automático tras el tiempo fijado en los ajustes
  del hogar (**Volver a automático tras**, 60 minutos por defecto) o cuando la
  estancia se vacía. Apagar el interruptor **Automatización** de una estancia
  deja sus lámparas como están. Al volver a activarlo, adopta las lámparas
  encendidas mientras tanto (si **Adoptar encendidos externos** está activado).
- **Encendido por movimiento** desactivado: la presencia ya no enciende ni apaga
  la estancia. Las lámparas ya encendidas siguen encendidas y siguen el día.
- **Seguimiento circadiano** desactivado: las lámparas solo se encienden y
  apagan, sin brillo ni color calculados.
- **Encendido desde Home Assistant**: un encendido simple desde una app, un
  asistente de voz o un botón recibe el brillo y el color de la estancia antes
  de salir: la lámpara se enciende bien de inmediato, en una sola orden, en
  lugar de mostrar un momento su último ajuste. Los grupos reciben así el
  brillo, y el color justo después.
- **Lo que toma un cambio a mano**: solo lo que cambió (ajuste del hogar **Un
  cambio a mano toma**). Una lámpara atenuada a mano sigue el color de la
  estancia; una lámpara con otro color conserva su parte del brillo y se apaga
  con la estancia. Elija **La lámpara entera** para dejar toda la lámpara, como
  antes.
- **Los cambios hechos fuera de Home Assistant** (regulador, app del
  fabricante) en una lámpara encendida también cuentan como control manual,
  una vez terminada la transición de la lámpara. Una lámpara que indica el
  mismo color en otro modo (una temperatura de color leída como xy) no se toma
  por un cambio.
- **El modo sueño** devuelve al automático las lámparas cambiadas a mano:
  siguen la noche.
- **Una lámpara que se vuelve a encender sola** tras no estar disponible
  (corte de luz, pérdida de red) se apaga en una estancia iluminada por
  presencia si nada pide luz allí; en una estancia iluminada, o si estaba
  adoptada, recibe la luz de la estancia.

Servicios:

- **Iniciar la hora de dormir** (`circadian_layers.bedtime`): modo sueño ahora o a
  una hora dada. El modo sueño termina solo con la primera presencia tras la
  hora de despertar.
- **Devolver las lámparas al automático** (`circadian_layers.reset_manual`): para
  algunas áreas o para todas las estancias.
- **Elegir la escena** (`circadian_layers.set_scene`): pone las estancias de
  varias áreas en la misma escena de una sola vez, por ejemplo `cinema` para el
  salón y la mesa juntos. `normal` vuelve al funcionamiento habitual.
- **Dejar lámparas al usuario** (`circadian_layers.set_manual`): pone
  lámparas (o solo su brillo o su color) en control manual, como si se hubieran
  cambiado a mano, o las devuelve al automático con **Manual** desactivado.
- **Recalibrar las lámparas** (`circadian_layers.recalibrate`): mide lo que
  cada lámpara de las estancias añade al sensor de luz propio de la estancia.
  Todas las lámparas se apagan, luego cada una sola pasa un momento a plena
  potencia, y se dejan como estaban. Mejor después de oscurecer. La compensación
  de la luz del día puede entonces empezar enseguida. Con **Olvidar**, las
  estancias olvidan en su lugar lo que aprendieron.

Cuando una lámpara pasa a control manual, Home Assistant emite el evento
`circadian_layers_manual_control`, con `entity_id`, `room`, `area_id` y `parts`
(brightness, color), para las automatizaciones.

**Hora de acostarse que cambia cada día.** La hora de acostarse guía la tarde
(luz reducida durante las 3 horas anteriores) y el comienzo de la noche. En los
ajustes del hogar, **Hora de acostarse desde una entidad** acepta un
`input_datetime` o un sensor de hora (por ejemplo una hora de oración más 30
minutos, o la alarma del móvil): mientras dé una hora, sustituye a la hora fija,
y el sensor **Fase circadiana** muestra la hora usada. El servicio **Iniciar la
hora de dormir** es distinto: no mueve la hora de acostarse, activa el modo
sueño (noche en todas partes) ahora o a la hora indicada, para una noche.

### Compensación de la luz del día

Desactivada por defecto. En **Configurar > Compensación de la luz del día (bucle
cerrado)**, actívela para el hogar y ajuste el **retardo para las nubes** (5 min
por defecto). Una estancia puede activarla o desactivarla para sí misma en sus
ajustes (vacío: el ajuste del hogar).

Cuando está activada, las lámparas de una estancia encendida solo aportan lo que
la luz del día no da: suben en cuanto la luz del día baja, y solo bajan cuando la
luz del día ha seguido más alta durante el retardo para las nubes, para que una
nube pasajera no las haga oscilar. Mientras la estancia está encendida nunca
bajan del 10 % del objetivo. La noche y las escenas Cine, Limpieza y Dormir no se
compensan.

Usa solo el sensor de luz **propio** de la estancia. Un sensor prestado de otra
estancia, o la cadena de respaldo, sigue sirviendo solo para decidir el
encendido.

Antes de empezar, la estancia aprende lo que cada una de sus lámparas añade al
sensor. Una vez oscuro el cielo, cada lectura estable (lámparas sin cambios
durante 90 segundos) es una muestra; la compensación empieza tras 3 lecturas con
potencias de lámparas distintas, normalmente al cabo de unas cuantas noches,
o enseguida con el servicio **Recalibrar las lámparas**. El
sensor de diagnóstico de la estancia muestra `daylight_compensation` (off,
no_own_sensor, learning o active), `daylight_lux` (la luz del día que las
lámparas no tienen que dar) y, para cada lámpara, `sensor_lux_per_1000_lm`.

### Redes Zigbee y grupos

Una orden a un **grupo** Zigbee (Zigbee2MQTT, deCONZ) es un broadcast: recorre
toda la red, y el coordinador Zigbee solo mantiene unos pocos broadcasts en
curso, cada uno durante varios segundos. Demasiados a la vez (varios grupos
adaptados en el mismo segundo, brillo y color enviados juntos) y el
coordinador pierde algunos: Zigbee2MQTT registra entonces errores
`dataRequestExt` y algunas lámparas se saltan un paso.

Circadian Layers marca el ritmo de sus órdenes:

- los grupos se reconocen por su lista de miembros (`group_entities`,
  `entity_id`) o por su modelo de dispositivo («Group» en Zigbee2MQTT); la
  opción de lámpara **Grupo de lámparas** fuerza la elección en un sentido u
  otro;
- un grupo recibe el brillo y luego el color, pasada la mitad de la transición,
  y solo la propiedad que cambia de forma visible (5/255 en brillo, 100 K en
  color);
- todas las órdenes del hogar pasan por una sola cola: al menos 300 ms entre
  dos órdenes, como mucho 4 órdenes de grupo cada 10 segundos, el encendido y
  el apagado primero;
- la adaptación progresiva de cada estancia se desplaza un tiempo fijo (de 0 a
  45 s), para que las estancias no envíen en el mismo segundo; una lámpara aún
  en transición no recibe nada nuevo, salvo si la decisión cambia (encendido,
  apagado, escena, modo sueño).

Ajustes, en **Configurar > Órdenes a las lámparas**: transición de adaptación
(30 s; de 30 a 45 s convienen a los grupos), retardo adicional entre brillo y
color (0 ms), intervalo mínimo entre dos órdenes (300 ms) y órdenes de grupo
cada 10 segundos (4). Si persisten errores, alargue la transición, baje el
presupuesto de grupos o controle las bombillas una a una en lugar del grupo
(cada orden llega entonces a una sola lámpara, sin broadcast). Los
diagnósticos de la integración (**Descargar diagnósticos**) muestran las
órdenes enviadas, retenidas, sustituidas y rechazadas, y la mayor ráfaga en
10 segundos.

Allí hay dos ajustes más: **Completar las órdenes de encendido** (activado
por defecto, véase Control de las luces) y **Detectar cambios hechos fuera de
Home Assistant** (activado por defecto). Desactive el segundo si una lámpara
indica valores por sí sola y pasa por error a control manual. El diagnóstico
también lista cada lámpara: lo que indica, lo último que se le pidió y si es
manual o adoptada.

## Valores por defecto

Iluminancia horizontal media, en lux.

| Estancia | Día | Tarde-noche | Noche |
|---|---|---|---|
| Pasillo o rellano | 100 | 40 | 3 |
| Escalera | 100 | 60 | 5 |
| Salón | 150 | 60 | 3 |
| Cocina | 300 | 100 | 5 |
| Dormitorio | 100 | 25 | 1 |
| Despacho | 300 | 150 | apagado |
| Baño | 200 | 80 | 3 |

## Solución de problemas

El sensor **Decisión** indica el motivo de la última decisión: automatización desactivada, encendido por movimiento desactivado, no permitido ahora, en pausa por ausencia, no hay nadie, sin luz
prevista, suficiente luz, sol suficientemente alto o se necesita luz. El sensor
**lúmenes que faltan** indica cuándo las lámparas de una estancia no son lo
bastante potentes para su objetivo.

Las estancias exteriores añaden dos motivos: de día fuera y fuera de la franja.

Un reinicio de Home Assistant lo conserva todo: interruptores, escenas,
lámparas en manual o adoptadas, estancias encendidas, modo sueño y una hora de
dormir programada.

**Reparaciones** (Ajustes > Reparaciones) avisa cuando una lámpara también está
en Adaptive Lighting (ambos se la disputarían) y sugiere luces o sensores
añadidos al área de una estancia que aún no están configurados. Una sugerencia
ignorada solo vuelve si la lista cambia. Un conflicto desaparece en cuanto
quitas la luz de Adaptive Lighting, y las entidades ocultas (LED de estado,
por ejemplo) nunca se sugieren.

También señala los ajustes que necesitan las automatizaciones: una lámpara sin
potencia, una estancia sin lámpara activa o sin sensor de presencia, un sensor
de luz que no da lux o nunca baja cerca de 0 en 24 horas (hay que calibrarlo),
un sensor de luz no disponible desde hace más de una hora, una lámpara no
disponible desde hace más de 24 horas y una entidad de hora de dormir o de despertar
que ya no existe o no da ninguna hora (las entidades de hora tienen 5 minutos tras
el arranque de Home Assistant antes de señalarse como no encontradas). Cada aviso desaparece solo una vez corregido; ignora los que describen
lo que quieres (una estancia sin sensor de presencia a propósito, por ejemplo).

**Luz medida con las lámparas apagadas, o lámpara encendida sin efecto.**
Cuando una estancia tiene su propio sensor de luz y la integración ha aprendido
lo que cada lámpara le añade (véase *Compensación de la luz del día*), compara,
con el cielo ya oscuro, la luz medida con la que deberían dar las lámparas. Si
la estancia está vacía, todas las lámparas indican que están apagadas y el
sensor sigue midiendo bastante más que la luz vista antes (más de 3 veces y más
de 20 lx, durante al menos 2 minutos), puede que una lámpara de un grupo no
recibiera el apagado: se reenvía a todas las lámparas de la estancia, dos veces
como máximo, con unos minutos de intervalo. Si la luz sigue, Reparaciones
muestra **Luz medida con todas las lámparas apagadas**, y no se envía nada más
hasta que la estancia se vuelva a encender. Tras un encendido desde la
oscuridad, una subida muy inferior a la esperada muestra **Lámpara encendida
sin efecto medible** (pruebe **Encender sin transición** en esa lámpara).
Ninguna comprobación se hace de día, con un sensor prestado o del hogar,
mientras esté encendida una lámpara de la zona que la estancia no controla, ni
mientras esté encendida una estancia vinculada u otra estancia que ilumine el
sensor. El sensor **Decisión** muestra `anomaly`, `anomaly_lamps`,
`anomaly_details` y `switch_off_retries`.

**Cómo se detecta una lámpara sin efecto.** Solo de noche (sol a más de 6° bajo
el horizonte). La referencia es la mediana de las lecturas hechas con todas las
lámparas apagadas durante los últimos 10 minutos: un pico breve del sensor no
cuenta, una subida que dura sí. La lectura con las lámparas encendidas es la
mediana de alrededor de un minuto, tomada 90 segundos después del encendido.
Reparaciones solo muestra el aviso tras dos encendidos seguidos sin efecto, con
las mismas lámparas; el primero solo se anota en el registro (nivel info) y en
los diagnósticos, y un encendido normal lo borra todo. El aviso da la
referencia, la lectura, la subida medida y la subida esperada: una referencia
bastante por encima del nivel habitual de la estancia a oscuras apunta al sensor
y no a la lámpara.

El ajuste de estancia **Comprobar el efecto de las lámparas** activa o desactiva
esta comprobación. Vacío, está activada, salvo si el sensor de luz pertenece a
otra zona que la estancia: las lámparas le añaden entonces demasiado poco para
que la comparación sea fiable. Desactívela si el sensor tiene ruido. La
comprobación de la luz medida con las lámparas apagadas no cambia.

## Referencias

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 y CIE TN 015:2023 (EDI melanópica).
- IES Lighting Handbook, 10.ª edición, y EN 12464-1:2021 (niveles de iluminancia).
