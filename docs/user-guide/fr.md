# Circadian Layers : guide d'utilisation

> **État :** version 1.0. Les valeurs par défaut suivent les références citées
> plus bas et l'usage réel ; adaptez-les à votre logement avec les intensités du
> foyer, le décalage de couleur du soir et les réglages de chaque pièce. Ce guide
> suit chaque version.

## Ce que fait l'intégration

Circadian Layers éclaire chaque pièce **juste assez, dans le bon blanc, au bon
moment**. Pour chaque pièce, elle calcule une cible de lumière qui suit le
soleil et les recommandations sur la lumière et le sommeil (Brown et al.,
*PLOS Biology*, 2022), puis répartit cette cible entre les lampes de la pièce
selon leur puissance réelle en lumens et leur couche.

## Principes

### Couches

Chaque lampe appartient à une couche :

| Couche | Exemples | Quand elle domine |
|---|---|---|
| Plafond | plafonniers, spots encastrés | soleil haut |
| Ambiance | lampadaires, lampes à poser, appliques | soleil bas et soirée |
| Tâche | lampe de bureau, éclairage sous meuble | quand on l'allume, ou en scène Travail |
| Nuit | veilleuses, rubans ambre bas | nuit |

La lumière vient d'en haut le jour et descend le soir, sans à-coup. Une pièce
sans lampe dans une couche reporte la part de cette couche sur une autre.

### Cibles de lumière par pièce

Chaque pièce a une cible en lux, fixée par son usage (passage, séjour, cuisine,
chambre, bureau, salle d'eau, escalier) et sa surface. L'intégration la convertit
en lumens et les répartit entre les lampes proportionnellement à leur puissance,
pour un éclairage homogène. Une lampe peut être la *lampe principale* de sa
couche : elle sert en premier, les autres complètent. Les lampes ne descendent
jamais sous leur minimum de variation, là où beaucoup scintillent.

L'option **occupant avec un besoin de lumière plus important** augmente les cibles
de la pièce de 50 %, par exemple pour une personne malvoyante.

Trois intensités, en % des cibles par défaut, règlent la quantité de lumière :
**Intensité du matin** (après le réveil, tant que le soleil est bas ; elle
rejoint celle du jour avant la fin de la matinée), **Intensité du jour** et
**Intensité du soir**. Ce sont des réglages du foyer (options de l'intégration,
100 % par défaut), qui peuvent dépasser 100 % pour plus de lumière. Chaque pièce
peut remplacer n'importe laquelle par sa propre valeur dans ses réglages ;
laissez le champ de la pièce vide pour utiliser celle du foyer. Le soir, le
plafond circadien s'applique toujours : une intensité du soir élevée peut être
rognée.

Les options de l'intégration ont aussi un **Décalage de couleur du soir** en
kelvins : il décale les plafonds de couleur du soir et la couleur de nuit de
toutes les pièces ; −300 K rend toutes les soirées et les nuits plus chaudes.

Le **Blanc le plus froid** (facultatif, dans les options de l'intégration)
plafonne la température de couleur de toutes les pièces, par exemple 4000 K si
5000 K à midi vous paraît trop froid ; une pièce peut avoir le sien dans ses
réglages. Vide : pas de plafond.

Une pièce peut aussi avoir sa propre **heure de coucher** (facultative, par
exemple une chambre d'enfant). Si elle est renseignée, la soirée, la couleur et
la nuit de la pièce la suivent ; sinon la pièce suit l'heure de coucher du foyer.
Le mode sommeil, la phase du foyer et le service de coucher restent communs au
foyer.

La cible suit la journée. Elle commence à baisser au coucher du soleil (à
70 % du chemin vers la valeur du soir à la fin du crépuscule) et atteint la valeur du
soir 1 heure avant le coucher. Le soir, la lumière descend : quand les lampes
d'ambiance sont à pleine puissance, le plafonnier compense de moins en moins, et
plus du tout dans la dernière heure avant le coucher ; la pièce est alors moins
éclairée plutôt qu'éclairée par le haut.

### Profils circadiens

Le soir, l'intégration limite la lumière qui atteint les yeux, mesurée en
*EDI mélanopique* (la part de la lumière qui agit sur le sommeil) :

| Profil | 3 h avant le coucher | 1 h avant le coucher | Nuit |
|---|---|---|---|
| Strict | 10 lx | 10 lx | 1 lx dans les chambres, 10 lx ailleurs |
| Modéré (par défaut) | 30 lx | 10 lx | 3 lx dans les chambres, 10 lx ailleurs |

Avec le profil modéré, la couche Tâche n'est pas limitée : on voit toujours son
plan de travail. La température de couleur baisse aussi : au plus 2400 K
3 h avant le coucher et 2200 K dès 1 h avant. Une fois la nuit tombée, elle
suit déjà le soleil jusqu'à 2200 K.

La présence n'allume jamais les lampes Tâche : une lampe de bureau s'allume
seulement quand quelqu'un l'allume (elle suit alors la luminosité et la couleur
de la pièce et s'éteint avec elle), ou en scènes Travail et Ménage.

Une exception : dans une pièce qui a des lampes Plafond et Tâche mais aucune
lampe d'Ambiance, les lampes Tâche remplacent les lampes d'Ambiance absentes le
soir. La présence les allume alors aussi, en douceur : rien avant la soirée,
puis une part de plus en plus grande de la lumière à l'approche du coucher,
pendant que le plafond s'efface (par exemple des réglettes sous les meubles qui
prennent le relais des spots d'une cuisine). Elles font de même pour la lueur
d'une pièce liée et la nuit sans veilleuse. Cette lumière reste sous la limite
du soir, même avec le profil modéré. Dans le capteur de décision de la pièce,
`share_from` indique pour chaque lampe la part de la lumière qu'elle porte pour
une couche absente de la pièce (par exemple `ambient: 0.4`).

Un troisième profil, **Personnalisé**, utilise vos propres valeurs : la limite
de lumière 3 heures et 1 heure avant le coucher, le blanc le plus froid à ces deux
moments, les limites de nuit (chambres et autres pièces), la couleur de nuit, et
si les lampes de tâche sont exemptées. Choisissez-le dans les réglages du foyer ;
ses valeurs sont demandées à la page suivante et partent de celles du profil
modéré. Une pièce peut utiliser un autre profil que celui du foyer dans ses
réglages (vide : celui du foyer).

### Phases de la journée

- **Nuit** : du coucher jusqu'à la première présence détectée après l'heure de
  réveil (7 h par défaut). Sans aucune présence, la nuit se termine 3 h après
  l'heure de réveil.
- **Matin** : après le réveil, tant que le soleil est bas et monte.
- **Journée** : le reste de la journée.
- **Soirée** : les 3 heures avant le coucher.

### Nuit et réveil

Le foyer a une heure de coucher et une heure de réveil. Une pièce peut avoir les
siennes (**Heure de coucher de la pièce**, **Heure de réveil de la pièce**), fixes
ou lues dans une entité ; un champ vide suit le foyer. La lumière de la pièce, le
réglage de ses détecteurs selon la période et l'option ci-dessous utilisent tous
les heures de la pièce.

**Réveil au premier mouvement** (option de pièce, désactivée par défaut) convient
aux chambres. Sans elle, un radar de présence repasse en mode jour dès la fin de
la nuit, voit la personne qui dort encore et allume la pièce. Avec elle, à partir
de l'heure de réveil :

- la pièce sort de la nuit pour ses cibles de lumière comme d'habitude, mais ses
  détecteurs gardent leur valeur de nuit et une présence ne l'allume pas
  (**Décision** affiche *En attente du premier mouvement*) ;
- la première détection **nouvelle** réveille la pièce : les valeurs de jour sont
  envoyées et la présence allume de nouveau. Une détection déjà en cours à
  l'heure de réveil ne compte pas. Un dormeur qui se retourne compte : donnez au
  radar un mode ou une sensibilité de nuit qui ignore les petits mouvements ;
- sans aucun mouvement, la pièce se réveille quand même après le **Délai maximal
  sans mouvement** (3 h par défaut) ;
- une pièce déjà allumée à l'heure de réveil garde sa lumière de nuit jusque-là.

L'option fonctionne aussi sans réglage des détecteurs selon la période : la pièce
attend alors seulement une nouvelle détection. Les lampes allumées à la main
fonctionnent comme d'habitude. Un redémarrage pendant l'attente ne réveille pas
la pièce.

**Heures données par un planning.** Chaque heure de coucher ou de réveil accepte
un `input_datetime` ou un capteur horaire, par exemple un planning pour le foyer
et un par pièce, avec les jours ouvrés et les vacances. Tant qu'il donne une
heure, il passe avant l'heure fixe ; sinon l'heure fixe de la pièce s'applique,
puis celle du foyer. Une entité indisponible depuis plus d'une heure est signalée
dans les Réparations. Avec un capteur qui donne une date et une heure (prochain
réveil), une valeur pour le lendemain ne s'applique qu'à partir du coucher qui la
précède.

Quand une pièce qui a l'option se réveille, Home Assistant émet l'événement
`circadian_layers_room_awake`, avec `room`, `area_id`, `at` (heure) et `cause`
(motion ou max_delay).

## Installation

1. Dans HACS, ouvrez le menu (⋮) > **Dépôts personnalisés**.
2. Ajoutez `https://github.com/lunarok/ha-circadian-layers` avec le type
   **Intégration**.
3. Cherchez **Circadian Layers**, téléchargez-la, puis redémarrez Home Assistant.

## Configuration

Tout se fait dans l'interface, sans YAML.

1. **Paramètres > Appareils et services > Ajouter une intégration > Circadian
   Layers.** Saisissez les réglages du foyer : heure de coucher, heure de réveil
   (la nuit se termine à la première présence détectée après elle) et profil
   circadien. Vous pourrez les modifier avec **Configurer**.
2. **Ajoutez une pièce** depuis la page de l'intégration. Choisissez une zone
   Home Assistant, puis son usage, sa surface et, si besoin, son propre délai d'extinction (vide : celui du
   foyer, 2 min par défaut). Les
   détecteurs de présence (mouvement, occupation, présence) et le capteur de
   luminosité trouvés dans la zone sont déjà sélectionnés. Deux options :
   **occupant avec un besoin de lumière plus important** et le comportement **la
   nuit sans veilleuse** (ambiance au minimum ou pas de lumière).
3. **Les lampes** sont rattachées automatiquement : toutes les lumières de la
   zone rejoignent la pièce. Une lumière dont le flux est trouvé dans
   l'appareil (par exemple « 806 lumen » dans un modèle Zigbee2MQTT, ou
   « plafonnier » dans le nom) est tout de suite utilisée par les
   automatisations ; une lumière masquée (LED d'état) ou dont le flux est
   inconnu est rattachée mais désactivée. Vérifiez-les dans **Modifier la
   pièce > Lampes** : ✓ = utilisée par les automatisations, ✗ = laissée tranquille.
   Pour chaque lampe : **Utilisée par les automatisations**, couche, flux en
   lumens (ou les watts et le type de lampe, pour l'estimer), **lampe
   principale** de sa couche, **niveau minimum** et **courbe de gradation**.
   Une lumière hors de la zone peut aussi y être rattachée. Une lampe
   désactivée n'est jamais pilotée, jamais comparée à Adaptive Lighting et plus
   jamais suggérée.

Déclarez soit un groupe de lumières, soit ses membres, jamais les deux :
l'intégration refuse le second, car chaque lampe recevrait deux commandes.

Réglages facultatifs de la pièce : **Allumage automatique à partir de / jusqu'à**
(un créneau journalier, qui peut passer minuit) et **Seulement quand ceci est
actif** (un capteur binaire, une entrée booléenne, un interrupteur ou un
planning, par exemple « scénario du matin terminé »). En dehors, la présence
n'allume pas la pièce ; une pièce déjà allumée le reste jusqu'à ce qu'elle se
vide. Option de lampe : **Rouge plutôt que blanc chaud la nuit**, pour les
lampes couleur.

**Lampes sans variation** (relais ou module d'interrupteur, mode de couleur
`onoff`) : elles ne reçoivent qu'allumer et éteindre, jamais de luminosité ni de
couleur. Les lampes variables de leur couche passent d'abord ; une lampe tout ou
rien ne s'allume, à pleine puissance, que si le besoin restant atteint son
**besoin minimal** (tout son flux par défaut) : elle ne donne jamais plus que
nécessaire ; baissez-le pour accepter un peu d'excès. Sinon elle reste éteinte et sa part va aux autres
couches : un grand miroir reste éteint un soir où il faut peu de lumière. Les lampes variables
sans température de couleur ne reçoivent jamais de couleur. **Nombre de
lampes** : pour un groupe de lampes identiques, saisissez le flux d'une lampe et
le nombre de lampes (compté automatiquement pour un groupe de lumières Home
Assistant). Une lampe qui ne répond pas (indisponible) sort du calcul jusqu'à
son retour : les autres lampes compensent.

**Pièces extérieures** (usage **Extérieur** : jardin, terrasse, façade,
parking) : elles ne suivent pas la courbe circadienne. Un second formulaire
demande : ce qui les allume (**Détection**, **Créneau**, ou **Créneau et
détection** : niveau réduit pendant le créneau, plein niveau sur détection), le
**niveau** (60 % du flux de chaque lampe par défaut, constant toute la nuit), un
**niveau réduit** appliqué après une heure facultative (par exemple 23:00) et
pendant le créneau sans détection, une **température de couleur** fixe (2700 K
par défaut, de 2200 à 3000 K) et le seuil d'obscurité. Elles ne s'allument que
quand il fait sombre : capteur de luminosité sous 20 lx (de nouveau jour
au-dessus de 50 lx) ou, sans capteur, soleil sous −2°. Le créneau va de
**Créneau à partir de** (vide : dès qu'il fait sombre) à **Créneau jusqu'à**
(vide : jusqu'au jour), quelle que soit la présence ou la pause en absence ; il
éteint les lampes à sa fin. La surface et le réglage de nuit sont ignorés
dehors, et il n'y a pas d'EDI mélanopique.

**Capteurs de luminosité de repli.** Une pièce lit, dans cet ordre : son
capteur de luminosité ; son **capteur de luminosité de repli** (par exemple
celui de la cuisine pour l'entrée) ; puis la chaîne du foyer réglée dans
**Configurer > Capteurs de luminosité de repli** (par exemple la station météo,
la couverture nuageuse, puis `sun.sun`), sauf si la pièce désactive **Utiliser
les capteurs de repli du foyer**. Le premier qui répond est utilisé ; un capteur
indisponible, inconnu ou muet depuis 30 minutes (réglage du foyer) est sauté
jusqu'à ce qu'il renvoie des valeurs. Chaque capteur de la chaîne indique comment
sa valeur devient des lux : lux (avec facteur et décalage), éclairement
énergétique en W/m² (environ 120 lx par W/m²), niveau 0-100 % (deux points),
couverture nuageuse combinée au soleil, ou soleil seul. Les capteurs de la
chaîne mesurent la lumière extérieure : une pièce intérieure n'en reçoit que sa
**part de la lumière extérieure** (2 % par défaut). Un capteur qui voit aussi
les lampes d'une autre pièce (capteur emprunté, ou partagé par plusieurs
pièces) ne sert qu'à décider d'allumer : tant que les lampes de cette pièce sont
allumées, la valeur lue avant est gardée, 30 minutes au plus, puis la source
suivante prend le relais. Les niveaux des lampes ne sont jamais vérifiés par le
capteur. Le capteur **Décision** affiche la source utilisée
(`measured_lux_source` : entité, rang 0 pour le capteur de la pièce, 1 pour son
repli, 2 et plus pour la chaîne, et si la valeur est gardée),
`measured_lux_raw`, `measured_lux` et `fallback_since`. Avec une chaîne vide,
rien ne change pour les pièces existantes.

**Pièces ouvertes.** Les pièces ouvertes l'une sur l'autre (salon, table,
véranda) se lient avec **Pièces ouvertes sur celle-ci** dans les réglages de
l'une ou l'autre. Les lampes d'une pièce liée ne comptent pas comme lumière du
jour sur le capteur de cette pièce : tant qu'elles sont allumées, la valeur lue
avant est gardée, comme pour un capteur partagé. Et tant qu'une pièce liée est
occupée et allumée, une pièce vide et sombre du même ensemble reçoit la
**Lumière à côté d'une pièce liée occupée** (20 % de sa cible par défaut, sur
ses lampes d'ambiance ; 0 la désactive), et s'éteint avec cette pièce. Le
capteur **Décision** affiche alors « Pièce liée allumée ».

**Plusieurs espaces dans une pièce.** Une pièce peut avoir plusieurs espaces,
par exemple un séjour avec un coin repas et un coin lecture, chacun avec ses
lampes, ses détecteurs et ses réglages, sans créer de zone Home Assistant par
espace. **Ajoutez une pièce**, choisissez la même zone Home Assistant, nommez
l'espace et choisissez les **Lampes de l'espace** ; indiquez la surface de
l'espace, pas celle de toute la pièce. La pièce sans nom d'espace est l'espace
principal : elle garde ses entités et toutes les lampes que les autres espaces
n'ont pas prises. Une lampe n'appartient qu'à un seul espace et garde ses
réglages quand elle en change ; une lampe ou un capteur ajouté plus tard à la
zone Home Assistant est suggéré pour l'espace principal. Supprimer un espace
rend ses lampes à l'espace principal.

Chaque espace a son appareil, à son nom, placé dans la zone Home Assistant de la
pièce (`switch.living_room_dining_corner_automation`), et la carte de tableau de
bord l'affiche sous la forme « Séjour · Coin repas ». La présence n'agit que sur
son propre espace. Comme les espaces partagent la même pièce, les lampes des
autres ne comptent pas comme lumière du jour sur le capteur de luminosité d'un
espace : tant qu'elles sont allumées, la valeur lue avant est gardée, comme pour
des pièces liées. Pour une lumière douce dans les espaces vides à côté d'un
espace occupé, liez-les aussi avec **Pièces ouvertes sur celle-ci**. Pour
changer le nom ou les lampes : **Modifier la pièce > Lampes de l'espace**.

Les actions **Choisir la scène**, **Rendre les lampes à l'automatique** et
**Réétalonner les lampes** s'appliquent à tous les espaces des zones Home
Assistant indiquées ; leur champ `zone` les limite à certains espaces, par leur
nom (`main` pour l'espace principal). Les événements
`circadian_layers_manual_control` et `circadian_layers_room_awake` ont une clé
`zone`, vide pour l'espace principal. Les Réparations signalent une lampe qui a
quitté la zone Home Assistant (elle est retirée de son espace), ou qui a été
supprimée, désactivée ou renommée.

Pour transformer des zones Home Assistant séparées en espaces d'une seule
pièce :

1. Notez les réglages de la pièce à fusionner (détecteurs, niveaux, réglage des
   détecteurs selon la période).
2. Déplacez ses appareils dans la zone Home Assistant de la pièce principale.
3. Ajoutez une pièce sur cette zone Home Assistant : nommez l'espace, choisissez
   les lampes et activez **Déplacer les lampes depuis leur autre espace**, pour
   qu'elles gardent leurs réglages. Reportez ensuite les réglages notés.
4. Supprimez l'ancienne pièce, que les Réparations signalent maintenant sans
   lampe active.

**Groupes de lampes** (groupes Zigbee2MQTT, deCONZ ou Home Assistant) : voir
*Réseaux Zigbee et groupes* dans *Pilotage des lumières*.

**Lampes avec une lumière d'accent** (un anneau RGB autour d'un panneau blanc de
plafonnier, par exemple AwoX) : une couleur allume l'anneau au lieu du panneau.
L'option de lampe **Blanc uniquement** ne leur envoie qu'une température de
couleur, limitée à leur plus chaude, jamais une couleur (ni du rouge la nuit).
Elle est activée par défaut pour les fabricants connus.

**Rubans LED qui restent noirs à l'allumage.** Certains contrôleurs de ruban
LED ne s'allument pas quand on les allume depuis l'arrêt avec une transition,
vers un niveau bas : Home Assistant les voit allumés, à la bonne luminosité,
mais ils restent noirs. L'option de lampe **Allumer sans transition** envoie la
commande qui allume la lampe sans aucune transition, y compris quand elle est
allumée depuis une application, un bouton ou un assistant vocal ; l'adaptation
progressive et l'extinction gardent la leur. Pour une lampe qui ne s'allume pas
directement à bas niveau même sans transition, le **niveau de démarrage** (vide
par défaut) l'allume d'abord à ce niveau, puis la descend vers sa cible 1,5 s
plus tard. Une fois allumée, elle descend jusqu'à son niveau minimum comme
d'habitude.

**Capteurs qui ne remontent que les changements.** Beaucoup de capteurs de
présence n'envoient leur luminosité que lorsqu'elle change : dans une pièce
sombre et vide, ils peuvent rester muets des heures tout en fonctionnant. Un
capteur de luminosité n'est jugé figé que si ni lui ni un autre capteur du même
appareil (occupation, dernière apparition…) n'a rien envoyé pendant le délai.
Chaque pièce peut fixer son propre délai (**Capteur de luminosité figé après**,
vide : celui du foyer) ; 0 veut dire jamais figé : seul un capteur indisponible
fait passer la pièce sur ses capteurs de repli.

**Réglage des détecteurs selon la période.** Beaucoup de radars de présence
ont un mode, une sensibilité ou un délai qui convient le jour mais pas la nuit :
un mode « présence » garde quelqu'un d'immobile sur le canapé, mais la nuit il
garde la pièce occupée pendant des heures pour un dormeur ou un animal endormi.
**Modifier la pièce > Réglage des détecteurs selon la période** donne à une
entité `select` ou `number` (zéro, une ou plusieurs lignes) une **valeur de
jour** et une **valeur de nuit**, par exemple `general_model` le jour et
`basic_detection` la nuit. La valeur de nuit est envoyée quand la pièce entre en
nuit (son heure de coucher, ou le mode sommeil), la valeur de jour à la fin de la
nuit (première présence après l'heure de réveil) ; chacune est renvoyée une fois
30 s plus tard, car beaucoup de ces réglages sont en écriture seule et l'entité
affiche la dernière valeur envoyée, pas celle de l'appareil. Le formulaire
n'accepte que des options du `select`, ou des nombres dans les limites du
`number`. Un réglage modifié à la main reste jusqu'à la bascule suivante. Au
démarrage et après un redémarrage de l'intégration, la valeur de la période en cours n'est
envoyée que si elle diffère de la dernière envoyée. Une entité indisponible
reçoit sa valeur à son retour (avertissement dans le journal). Le capteur
**Décision** affiche `sensor_settings` : période en cours et dernière bascule
(heure et, par entité, `ok`, `failed` ou `waiting`). La présence est toujours
calculée avec les mêmes détecteurs. Attention, la nuit commence à l'heure de
coucher : au séjour, une personne immobile devant la télévision après cette
heure n'est plus vue dans un mode « mouvement » ; donnez au besoin une heure de
coucher plus tardive à cette pièce.
Avec **Réveil au premier mouvement**, la valeur de jour attend ce mouvement (voir *Nuit et réveil*).

Les modifications des réglages, des pièces ou des lampes s'appliquent
2 secondes après la dernière enregistrée : l'intégration redémarre alors une
fois, et ses entités sont brièvement indisponibles. Plusieurs modifications à
la suite ne provoquent qu'un seul redémarrage.

## Entités

Chaque pièce reçoit un appareil **Circadian Layers** placé dans sa zone : le
nom des entités commence donc par celui de la pièce.

Les interrupteurs de la pièce sont des entités de configuration : éteindre
toute la zone (« éteins la chambre » depuis un assistant vocal, l'appli ou un
bouton) éteint ses lumières mais laisse ces interrupteurs tels quels.

- **Automatisation** : la pièce est-elle gérée par l'intégration. Coupé, il
  laisse toutes les lampes tranquilles, même une lampe allumée à la main. Pour
  ne couper que l'allumage sur présence, coupez plutôt **Allumage sur
  mouvement**.
- **Adopter les allumages externes**, **Allumage sur mouvement** et **Suivi
  circadien** : trois interrupteurs, activés par défaut, que des scénarios
  peuvent changer. Voir Pilotage des lumières.
- **Détecteur : …** : un interrupteur par capteur de présence, dans la section
  configuration. Éteignez-le pour ignorer ce capteur, par exemple un capteur qui
  voit aussi le couloir.
- **Présence** : allumée tant qu'un capteur détecte quelqu'un, puis pendant le
  délai d'extinction après la dernière détection. Un capteur déjà éteint au
  démarrage de Home Assistant ne compte pas comme une présence récente.
- **Éclairement visé**, **Température de couleur visée**, **EDI mélanopique** et
  **Lumens demandés** : ce que la pièce doit recevoir maintenant.
- **Lumens manquants** (diagnostic) : la lumière que les lampes ne peuvent pas
  fournir. Au-dessus de zéro, les lampes sont trop faibles pour la cible.
- **Décision** : pourquoi la pièce est éclairée ou non. Ses attributs donnent le
  niveau mesuré, le seuil, la puissance prévue pour chaque lampe et la façon
  dont elle est pilotée (`kind` : onoff, brightness, color_temp ou color), les
  lampes qui ne répondent pas (`unavailable_lamps`) et, quand la pièce n'est
  pas autorisée, ce qui l'en empêche (`not_allowed_by` : allow_entity ou
  schedule).
- **Phase circadienne** (diagnostic) : la phase de la pièce, avec son heure de
  coucher (`bedtime`), son heure de réveil (`wake_time`) et `wake_pending` (vrai
  entre l'heure de réveil et le premier mouvement).
- **Scène** : normal, ménage (toutes les lampes à fond), cinéma (lumière
  d'ambiance faible), sommeil (éclairage de nuit) ou travail (niveau de journée
  gardé le soir, plus de lumière de tâche).
- **Intensité** (10 à 200 %, 100 % par défaut) : ajuste aussitôt les cibles
  de la pièce, sans redémarrer l'intégration, pour des scénarios (invités, mal
  de tête) ou un variateur. Le plafond circadien s'applique toujours le soir.
- **Adaptation** (configuration) : luminosité et couleur (par défaut),
  luminosité seule ou couleur seule. La partie laissée de côté n'est jamais
  envoyée, et la changer à la main n'est pas un contrôle manuel.

Seuls le sélecteur **Scène** et l'**Intensité** sont des entités ordinaires. Les capteurs (cibles,
lumens, présence, décision) sont des entités de diagnostic et les interrupteurs
des entités de configuration : Home Assistant les écarte des cartes de zone et
des tableaux de bord générés, mais les automatisations, les scripts et la page
de l'appareil les utilisent comme d'habitude.

Entités du foyer : **Mode sommeil** (nuit partout), **Pause en absence** et
**Phase circadienne**, dont les attributs donnent les heures avant le coucher,
l'élévation du soleil et la part de chaque couche.

Les valeurs sont arrondies (1 lx, ou 0,1 lx pour un EDI mélanopique
sous 10 lx ; 10 K ; 10 lm) et publiées seulement quand elles
changent d'au moins 2 % (au moins une fois toutes les 15 minutes), pour limiter
la taille de l'historique. Les lampes suivent toujours le calcul exact. Les
attributs détaillés de **Décision** (niveau mesuré, seuil, lampes) et de **Phase
circadienne** (heures avant le coucher, soleil, part des couches) ne montrent que
l'état actuel : ils ne sont pas gardés dans l'historique et peuvent
avoir jusqu'à une minute de retard. L'état lui-même est toujours publié aussitôt.

Sans capteur de luminosité, la pièce est considérée sombre dès que quelqu'un
est présent.

**Capteur de luminosité qui ne donne pas des lux.** N'importe quel capteur
numérique peut être choisi, y compris la « luminance » de détecteurs de présence
comme le Tuya TS0601, qui ont leur propre unité et indiquent bien plus que zéro
dans le noir. Étalonnez-le depuis **Modifier la pièce > Étalonner le capteur de
luminosité** : l'assistant éteint les lampes de la pièce, puis les allume à 40 %
et à 100 %, attend que le capteur se stabilise et affiche sa valeur à chaque
fois. Saisissez la valeur d'un luxmètre posé à côté du capteur (une appli de
téléphone suffit), ou laissez le champ vide : sans aucune valeur de luxmètre,
seul le fond mesuré dans le noir est retiré. L'écran de résultat montre la
correction `lux = (valeur − décalage) × facteur` et sa linéarité (R² ; sous 0,95
le capteur n'est pas linéaire et la correction est approximative) avant
l'enregistrement. Faites-le le soir ou volets fermés ; les lampes reviennent à
leur état d'avant. Le capteur **Décision** montre la valeur brute `sensor_value`
et la valeur corrigée `measured_lux`. Changer de capteur dans les réglages de la
pièce supprime son étalonnage. Une pièce qui utilise le capteur d'une autre
pièce, comme capteur principal ou de repli, reprend l'étalonnage fait dans cette
pièce, sauf si elle l'étalonne elle-même.

## Carte pour tableau de bord

L'intégration fournit une carte pour les tableaux de bord. Elle se charge
toute seule : aucune ressource à ajouter. Modifiez un tableau de bord, choisissez
**Ajouter une carte** puis **Circadian Layers**, ou écrivez
`type: custom:circadian-layers-card` dans une carte manuelle. Si la carte
n'apparaît pas après une installation ou une mise à jour, rechargez la page (dans
l'application compagnon : Paramètres > Application compagnon > Débogage >
Réinitialiser le cache de l'interface).

La carte affiche :

- en haut, la **Phase circadienne** et l'heure du coucher, avec les
  interrupteurs **Mode sommeil** et **Pause en absence** ;
- pour chaque pièce : une ampoule allumée quand l'intégration éclaire la pièce,
  la **Décision**, une icône de présence, l'éclairement et la température de
  couleur visés (avec une pastille de ce blanc), les interrupteurs
  **Automatisation** et **Allumage sur mouvement**, le curseur **Intensité** et
  la **Scène**.

Touchez le nom d'une pièce pour ouvrir sa **Décision**, avec la puissance prévue
pour chaque lampe, ou la phase pour voir les heures avant le coucher et la part
de chaque couche. Les libellés suivent la langue de l'utilisateur de Home
Assistant.

Options, dans le YAML de la carte :

| Option | Par défaut | Rôle |
|---|---|---|
| `title` | aucun | Titre au-dessus de la carte |
| `rooms` | toutes les pièces | Identifiants de zone ou noms des pièces à afficher, dans cet ordre |
| `show_household` | `true` | Afficher la phase, l'heure du coucher et les interrupteurs du foyer |

## Pilotage des lumières

- **Allumage** : quand quelqu'un est présent et que la pièce est plus sombre que
  sa cible, les lampes s'allument au niveau et à la couleur prévus (fondu d'une
  seconde).
- **Suivi de la journée** : tant que la pièce est éclairée, les lampes suivent
  le plan chaque minute avec un fondu lent (30 secondes par défaut). Une commande n'est
  envoyée que si le changement se voit.
- **Maintien** : une fois allumée, la pièce reste éclairée tant que quelqu'un est
  là, même si le capteur de luminosité voit assez de lumière, car il voit les
  lampes elles-mêmes.
- **Extinction** : quand la pièce se vide (après le délai d'extinction), pendant
  la pause en absence, ou quand aucune lumière n'est prévue (la nuit dans une
  pièce sans veilleuse).
- **Couleur** : en kelvins pour les lampes blanches. Sous le blanc le plus chaud
  d'une lampe, les lampes couleur reçoivent ce même blanc chaud en couleur ; les
  lampes seulement blanches restent à leur blanc le plus chaud.
- **Allumages externes** : un simple allumage, extinction ou basculement depuis
  une application, un assistant vocal, un bouton ou un interrupteur mural est
  suivi (**Adopter les allumages externes** activé). Une lampe allumée ainsi
  reçoit la luminosité et la couleur de la pièce et s'éteint avec elle ; elle
  reste aussi allumée dans une pièce sans capteur de présence. Une lampe éteinte
  dans une pièce éclairée reste éteinte.
- **Contrôle manuel** : une commande qui fixe une luminosité, une couleur ou un
  effet (ou toute commande quand **Adopter les allumages externes** est coupé)
  laisse cette lampe tranquille. Elle revient en automatique après le délai
  réglé dans les paramètres du foyer (**Retour en automatique après**, 60 minutes
  par défaut) ou quand la pièce se vide. Éteindre l'interrupteur
  **Automatisation** d'une pièce laisse ses lampes telles quelles. Le
  rallumer adopte les lampes allumées entre-temps (si **Adopter les allumages
  externes** est activé).
- **Allumage sur mouvement** coupé : la présence n'allume ni n'éteint plus la
  pièce. Les lampes déjà allumées le restent et continuent de suivre la journée.
- **Suivi circadien** coupé : les lampes sont seulement allumées et éteintes,
  sans luminosité ni couleur calculées.
- **Allumage par Home Assistant** : un simple allumage depuis une appli, un
  assistant vocal ou un bouton reçoit la luminosité et la couleur de la pièce
  avant de partir : la lampe s'allume tout de suite comme il faut, en une seule
  commande, au lieu de montrer un instant son dernier réglage. Les groupes
  reçoivent ainsi la luminosité, et la couleur juste après.
- **Ce que reprend un changement à la main** : seulement ce qui a changé
  (réglage du foyer **Un changement à la main reprend**). Une lampe dont on a
  changé la luminosité continue de suivre la couleur de la pièce ; une lampe
  dont on a changé la couleur garde sa part de luminosité et s'éteint avec la
  pièce. Choisissez **Toute la lampe** pour laisser la lampe entière, comme
  avant.
- **Les changements faits hors de Home Assistant** (variateur, appli du
  fabricant) sur une lampe allumée comptent aussi comme contrôle manuel, une
  fois la transition de la lampe terminée. Une lampe qui signale la même
  couleur dans un autre mode (une température de couleur relue en xy) n'est pas
  prise pour un changement.
- **Le mode sommeil** rend les lampes changées à la main à l'automatique :
  elles suivent la nuit.
- **Une lampe qui se rallume toute seule** après avoir été indisponible
  (coupure de courant, perte du réseau) est éteinte dans une pièce éclairée par
  la présence quand rien n'y demande de lumière ; dans une pièce éclairée, ou si
  elle était adoptée, elle reçoit la lumière de la pièce.

Services :

- **Lancer le coucher** (`circadian_layers.bedtime`) : mode sommeil maintenant,
  ou à une heure donnée. Le mode sommeil s'arrête seul à la première présence
  après l'heure de réveil.
- **Rendre les lampes à l'automatique** (`circadian_layers.reset_manual`) : pour
  certaines zones ou pour toutes les pièces.
- **Choisir la scène** (`circadian_layers.set_scene`) : met les pièces de
  plusieurs zones dans une même scène en un seul appel, par exemple `cinema`
  pour le salon et la table ensemble. `normal` revient au fonctionnement
  habituel.
- **Laisser des lampes à l'utilisateur** (`circadian_layers.set_manual`) :
  met des lampes (ou seulement leur luminosité ou leur couleur) en contrôle
  manuel, comme si on les avait changées à la main, ou les rend à l'automatique
  avec **Manuel** désactivé.
- **Réétalonner les lampes** (`circadian_layers.recalibrate`) : mesure ce que
  chaque lampe des pièces ajoute au capteur de lumière propre de la pièce.
  Toutes les lampes s'éteignent, puis chacune seule passe un instant à pleine
  puissance, et elles sont remises comme avant. De préférence après la nuit
  tombée. La compensation de la lumière du jour peut alors démarrer tout de
  suite. Avec **Oublier**, les pièces oublient plutôt ce qu'elles ont appris.

Quand une lampe passe en contrôle manuel, Home Assistant émet l'événement
`circadian_layers_manual_control`, avec `entity_id`, `room`, `area_id` et
`parts` (brightness, color), pour les automatisations.

**Heure de coucher qui change chaque jour.** L'heure de coucher pilote la
soirée (lumière réduite pendant les 3 heures qui la précèdent) et le début de la
nuit. Dans les réglages du foyer, **Heure de coucher depuis une entité** accepte
un `input_datetime` ou un capteur horaire (par exemple une heure de prière plus
30 minutes, ou le réveil du téléphone) : tant qu'il donne une heure, il remplace
l'heure fixe, et le capteur **Phase circadienne** affiche l'heure retenue. Le
service **Lancer le coucher** est différent : il ne déplace pas l'heure de
coucher, il active le mode sommeil (nuit partout) maintenant ou à l'heure
donnée, pour une nuit.

### Compensation de la lumière du jour

Coupée par défaut. Dans **Configurer > Compensation de la lumière du jour
(boucle fermée)**, activez-la pour le foyer et réglez le **délai pour les
nuages** (5 min par défaut). Une pièce peut l'activer ou la couper pour
elle-même dans ses réglages (vide : le réglage du foyer).

Quand elle est activée, les lampes d'une pièce allumée n'apportent que ce que le
jour ne donne pas : elles montent dès que le jour baisse, et ne redescendent
qu'une fois le jour resté plus fort pendant le délai pour les nuages, pour qu'un
nuage qui passe ne les fasse pas pomper. Tant que la pièce est allumée, elles ne
descendent jamais sous 10 % de la cible. La nuit et les scènes Cinéma, Ménage et
Sommeil ne sont pas compensées.

Elle n'utilise que le capteur de lumière **propre** de la pièce. Un capteur
emprunté à une autre pièce, ou la chaîne de secours, ne sert toujours qu'à
décider l'allumage.

Avant de démarrer, la pièce apprend ce que chacune de ses lampes ajoute au
capteur. Une fois la nuit tombée, chaque mesure stable (lampes inchangées
depuis 90 secondes) est un échantillon ; la compensation démarre après 3 mesures
avec des puissances de lampes différentes, en général au bout de quelques
soirées, ou tout de suite avec le service **Réétalonner les lampes**. Le capteur de diagnostic de la pièce affiche `daylight_compensation`
(off, no_own_sensor, learning ou active), `daylight_lux` (la lumière du jour que
les lampes n'ont pas à fournir) et, pour chaque lampe, `sensor_lux_per_1000_lm`.

### Réseaux Zigbee et groupes

Une commande à un **groupe** Zigbee (Zigbee2MQTT, deCONZ) part en broadcast :
elle parcourt tout le réseau, et le coordinateur Zigbee ne garde que quelques
broadcasts en cours, chacun pendant plusieurs secondes. Trop à la fois
(plusieurs groupes adaptés dans la même seconde, luminosité et couleur
envoyées ensemble) et le coordinateur en perd : Zigbee2MQTT note alors des
erreurs `dataRequestExt` et des lampes sautent une étape.

Circadian Layers rythme ses commandes :

- les groupes sont reconnus à leur liste de membres (`group_entities`,
  `entity_id`) ou à leur modèle d'appareil (« Group » dans Zigbee2MQTT) ;
  l'option de lampe **Groupe de lampes** force le choix dans un sens ou l'autre ;
- un groupe reçoit la luminosité, puis la couleur une fois la moitié de la
  transition passée, et seulement la propriété qui change de façon visible
  (5/255 en luminosité, 100 K en couleur) ;
- toutes les commandes du foyer passent par une seule file : au moins 300 ms
  entre deux commandes, au plus 4 commandes de groupe par 10 secondes,
  l'allumage et l'extinction en premier ;
- l'adaptation progressive de chaque pièce est décalée d'une durée fixe (0 à
  45 s), pour que les pièces n'envoient pas dans la même seconde ; une lampe
  encore en transition ne reçoit rien de nouveau, sauf si la décision change
  (allumage, extinction, scène, mode sommeil).

Réglages, dans **Configurer > Commandes aux lampes** : transition d'adaptation
(30 s ; 30 à 45 s conviennent aux groupes), délai supplémentaire entre
luminosité et couleur (0 ms), intervalle minimal entre deux commandes (300 ms)
et commandes de groupe par 10 secondes (4). Si des erreurs persistent,
allongez la transition, baissez le budget de groupes, ou pilotez les ampoules
une à une plutôt que le groupe (chaque commande n'atteint alors qu'une lampe,
sans broadcast). Les diagnostics de l'intégration (**Télécharger les
diagnostics**) montrent les commandes envoyées, retenues, remplacées et
refusées, et la plus grosse rafale sur 10 secondes.

Deux autres réglages s'y trouvent : **Compléter les commandes d'allumage**
(activé par défaut, voir Pilotage des lumières) et **Détecter les changements
faits hors de Home Assistant** (activé par défaut). Désactivez le second si une
lampe signale des valeurs d'elle-même et passe à tort en contrôle manuel. Les
diagnostics listent aussi chaque lampe : ce qu'elle signale, ce qui lui a été
demandé en dernier, et si elle est manuelle ou adoptée.

## Valeurs par défaut

Éclairement horizontal moyen, en lux.

| Pièce | Journée | Soirée | Nuit |
|---|---|---|---|
| Passage (entrée, palier) | 100 | 40 | 3 |
| Escalier | 100 | 60 | 5 |
| Séjour | 150 | 60 | 3 |
| Cuisine | 300 | 100 | 5 |
| Chambre | 100 | 25 | 1 |
| Bureau | 300 | 150 | éteint |
| Salle d'eau | 200 | 80 | 3 |

## Dépannage

Le capteur **Décision** donne la raison de la dernière décision : automatisation désactivée, allumage sur mouvement coupé, non autorisé pour l'instant, en pause pendant l'absence, personne,
aucune lumière prévue, assez clair, soleil assez haut, ou lumière nécessaire. Le
capteur **lumens manquants** indique quand les lampes d'une pièce ne sont pas
assez puissantes pour sa cible.

Les pièces extérieures ajoutent deux raisons : il fait jour dehors, et hors du créneau.

Un redémarrage de Home Assistant conserve tout : interrupteurs, scènes, lampes
en manuel ou adoptées, pièces allumées, mode sommeil et coucher programmé.

Les **Réparations** (Paramètres > Réparations) préviennent quand une lampe est
aussi dans Adaptive Lighting (les deux se la disputeraient), et suggèrent les
lumières ou capteurs ajoutés à la zone d'une pièce mais pas encore configurés.
Une suggestion ignorée ne revient que si la liste change. Un conflit disparaît
dès que la lampe est retirée d'Adaptive Lighting, et les entités masquées (LED
d'état, par exemple) ne sont jamais suggérées.

Elles signalent aussi les réglages nécessaires aux automatisations : une lampe
sans puissance, une pièce sans lampe active ou sans capteur de présence, un
capteur de luminosité qui ne donne pas de lux ou ne descend jamais près de 0 en
24 heures (il doit être étalonné), un capteur de luminosité indisponible depuis
plus d'une heure, une lampe indisponible depuis plus de 24 heures, et une entité
d'heure de coucher ou de réveil qui n'existe plus ou ne donne pas d'heure (les
entités d'heure ont 5 minutes après le démarrage de Home Assistant avant d'être
signalées comme introuvables). Chaque alerte disparaît d'elle-même une
fois corrigée ; ignorez celles qui décrivent ce que vous voulez (une pièce
volontairement sans capteur de présence, par exemple).

**Lumière mesurée lampes éteintes, ou lampe allumée sans effet.** Quand une
pièce a son propre capteur de luminosité et que l'intégration a appris ce que
chaque lampe y ajoute (voir *Compensation de la lumière du jour*), elle compare,
une fois le ciel noir, la lumière mesurée à celle que les lampes devraient
donner. Si la pièce est vide, que toutes les lampes se disent éteintes et que le
capteur mesure encore nettement plus que la lumière vue auparavant (plus de
3 fois et plus de 20 lx, pendant au moins 2 minutes), une lampe d'un groupe a pu
manquer l'extinction : elle est renvoyée à toutes les lampes de la pièce, deux
fois au plus, à quelques minutes d'intervalle. Si la lumière reste, les
Réparations affichent **Lumière mesurée toutes lampes éteintes**, et plus rien
n'est envoyé jusqu'au prochain allumage de la pièce. Après un allumage depuis le
noir, une hausse très inférieure à ce que les lampes devraient apporter affiche
**Lampe allumée sans effet mesurable** (essayez **Allumer sans transition** sur
cette lampe). Aucune de ces vérifications n'a lieu en journée, avec un capteur
emprunté ou du foyer, quand une lampe de la zone que la pièce ne pilote pas est
allumée, ni quand une pièce liée ou une autre pièce qui éclaire le capteur est
allumée. Le capteur **Décision** montre `anomaly`, `anomaly_lamps`,
`anomaly_details` et `switch_off_retries`.

**Comment une lampe sans effet est repérée.** Seulement la nuit (soleil à plus
de 6° sous l'horizon). La référence est la médiane des lectures faites toutes
lampes éteintes pendant les 10 dernières minutes : un pic bref du capteur ne
compte pas, une hausse qui dure compte. La lecture lampes allumées est la
médiane d'environ une minute, prise 90 secondes après l'allumage. Les
Réparations n'affichent l'alerte qu'après deux allumages de suite sans effet,
avec les mêmes lampes ; le premier est seulement noté dans le journal (niveau
info) et les diagnostics, et un allumage normal efface tout. L'alerte donne la
référence, la lecture, la hausse mesurée et la hausse attendue : une référence
nettement au-dessus du niveau habituel de la pièce éteinte désigne le capteur
plutôt que la lampe.

Le réglage de pièce **Vérifier l'effet des lampes** active ou coupe cette
vérification. Vide, elle est active, sauf si le capteur de luminosité est
rattaché à une autre zone que la pièce : les lampes y ajoutent alors trop peu
pour que la comparaison soit fiable. Coupez-la si le capteur est bruité. La
vérification de la lumière mesurée toutes lampes éteintes n'est pas concernée.

## Références

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 et CIE TN 015:2023 (EDI mélanopique).
- IES Lighting Handbook, 10e édition, et EN 12464-1:2021 (niveaux d'éclairement).
