[English](README.md) · [Español](README.es.md) · **Français**

# <img src="assets/alebrije-logo.png" alt="Alebrije" height="46" align="top" /> Alebrije Slicer

**Le trancheur tout-en-un pour la Snapmaker U1 : du fichier téléchargé à l'impression surveillée, sans jamais quitter le programme.**

![version](https://img.shields.io/badge/version-1.0-2da44e) ![Windows](https://img.shields.io/badge/Windows-0969da) ![Snapmaker U1](https://img.shields.io/badge/Snapmaker%20U1-8250df) ![AGPL-3.0](https://img.shields.io/badge/AGPL--3.0-57606a)

<p align="center">
  <img src="assets/00-intro.gif" alt="Alebrije Slicer" width="820" />
</p>

Alebrije Slicer réunit dans une seule application tout le flux de l'impression 3D multicolore —importer, convertir, colorer, régler, trancher, envoyer et surveiller— pour que vous n'ayez plus à jongler entre des logiciels, des onglets de navigateur ou l'écran de la machine. Sept avantages le résument :

### Sommaire

1. [Un seul programme, n'importe quel modèle — conversion de profil automatique](#p1)
2. [Jusqu'à trois modèles à la fois — un trancheur, trois plateaux](#p2)
3. [Gestion des couleurs claire — vos vraies couleurs, ou appariement automatique](#p3)
4. [Réglages de la machine, dans le même programme](#p4)
5. [Modules Caméras et G-code — voir et comprendre l'impression en cours](#p5)
6. [Surveillance par intelligence artificielle](#p6)
7. [Bobines, inventaire et coûts en temps réel](#p7)
- [Configuration requise](#requisitos)

---

<a id="p1"></a>

## 1. Un seul programme, n'importe quel modèle — conversion de profil automatique

Module : ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

Téléchargez le modèle que vous voulez, d'où vous voulez —un dépôt de modèles, une marketplace ou le fichier que quelqu'un vous a envoyé— et ouvrez-le directement. Alebrije Slicer reconnaît le format (STL, 3MF, OBJ, même les projets déjà peints) et **génère tout seul le bon profil pour la Snapmaker U1** : buses, plateau, vitesses et températures prêts dès la première seconde.

Fini les ponts de conversion, les profils à importer à la main et le second logiciel juste pour « traduire » le fichier. Là où d'autres flux de travail vous obligent à enchaîner les outils et à deviner quel réglage correspond à votre machine, ici vous **ouvrez et c'est parti** : le modèle arrive sur le plateau avec le profil officiel déjà appliqué.

<p align="center">
  <img src="assets/01-importar.gif" alt="Du modèle téléchargé depuis MakerWorld au tranchage, sans quitter le programme — processus réel, accéléré." width="820" />
  <br /><sub><em>Du modèle téléchargé depuis MakerWorld au tranchage, sans quitter le programme — processus réel, accéléré.</em></sub>
</p>

---

<a id="p2"></a>

## 2. Jusqu'à trois modèles à la fois — un trancheur, trois plateaux

Module : ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

Travaillez sur **jusqu'à trois modèles différents en même temps**, chacun sur son propre plateau, avec ses positions, copies, couleurs et tranchage indépendants. Et chaque modèle peut contenir **plusieurs plaques de modélisation** —dans l'exemple, une fusée répartie sur six plaques (coque, moteurs, ailerons, supports…)— organisées sans perdre de vue l'ensemble.

Pendant qu'un plateau imprime, Alebrije Slicer **protège votre travail** : il vous empêche d'envoyer par erreur l'impression d'une autre plaque vers cette même machine tant qu'elle est occupée. Mais vous *pouvez* ouvrir et revoir le modèle **déjà tranché** des autres plateaux pour connaître à l'avance **la quantité de filament nécessaire et la durée**, et le laisser prêt à envoyer dès que l'imprimante se libère.

Vous passez d'un plateau à l'autre d'un clic et ne perdez jamais le travail d'un plateau en en touchant un autre — la différence entre un bureau rangé avec trois projets ouverts et devoir en fermer un pour en commencer un autre.

> Remarque : ces « plateaux » ne sont pas les plaques d'un seul fichier, mais trois espaces de travail complets cohabitant dans le même trancheur.

<p align="center">
  <img src="assets/02-camas.gif" alt="Passage d'un plateau à l'autre avec les modèles déjà tranchés — processus réel, accéléré." width="820" />
  <br /><sub><em>Passage d'un plateau à l'autre avec les modèles déjà tranchés — processus réel, accéléré.</em></sub>
</p>

<p align="center">
  <img src="assets/02-placas-camas.png" alt="Barre des plateaux : Plateau 1 (Jaguar) en impression + Plateau 2 (Starship, 6 plaques) — 2 sur 3 utilisés." width="820" />
  <br /><sub><em>Barre des plateaux : Plateau 1 (Jaguar) en impression + Plateau 2 (Starship, 6 plaques) — 2 sur 3 utilisés.</em></sub>
</p>

<p align="center">
  <img src="assets/02-tres-camas.png" alt="Chaque imprimante accepte jusqu'à 3 plateaux ; ici chargement d'un modèle dans le deuxième." width="820" />
  <br /><sub><em>Chaque imprimante accepte jusqu'à 3 plateaux ; ici chargement d'un modèle dans le deuxième.</em></sub>
</p>

---

<a id="p3"></a>

## 3. Gestion des couleurs claire — vos vraies couleurs, ou appariement automatique

Module : ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

Les couleurs que vous voyez à l'écran sont les vraies couleurs chargées dans votre imprimante. Alebrije Slicer **lit la palette chargée dans chaque emplacement (slot)** et vous laisse affecter chaque zone du modèle à la couleur que vous avez réellement montée —ou laisser le programme faire l'**appariement automatique à la couleur la plus proche** parmi celles enregistrées.

Chaque pièce et chaque zone peinte est identifiée séparément : vous sélectionnez une zone, elle se met en surbrillance, et vous l'envoyez vers l'emplacement de votre choix (T1, T2, T3…). Si le modèle était déjà peint, Alebrije conserve ces zones d'origine et vous demande seulement de décider vers quel matériau réel elles vont. Là où d'autres solutions vous font faire correspondre les couleurs à l'aveugle en croisant les doigts, ici **ce que vous concevez est exactement ce qui sort de la machine**.

**Mélanges de couleur :** besoin d'une couleur que vous n'avez pas en bobine ? Alebrije Slicer crée un **mélange** à partir de deux filaments réels ou plus —par exemple « 60 % T1 + 40 % T2 »— que l'imprimante alterne couche par couche, et le propose comme **une couleur de plus** à affecter à n'importe quelle pièce —ou à n'importe quelle zone peinte— du modèle. Il se tranche avec le vrai moteur Snapmaker Orca, et l'onglet **Résultat** vous indique à l'avance **combien de changements de tête** l'impression effectuera, pour que vous sachiez ce que cela implique.

<p align="center">
  <img src="assets/03-colores.gif" alt="Gestion des couleurs en action — peindre par zones et affecter des emplacements, avec le tranchage accéléré (processus réel)." width="820" />
  <br /><sub><em>Gestion des couleurs en action — peindre par zones et affecter des emplacements, avec le tranchage accéléré (processus réel).</em></sub>
</p>

<p align="center">
  <img src="assets/03b-mezclas.gif" alt="Mélanges de couleur : une couleur nouvelle faite de plusieurs filaments réels, appliquée à la pièce — tranchée avec le moteur Snapmaker Orca." width="820" />
  <br /><sub><em>Mélanges de couleur : une couleur nouvelle faite de plusieurs filaments réels, appliquée à la pièce — tranchée avec le moteur Snapmaker Orca.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-pantalla.png" alt="L'écran couleurs du modèle : peindre par zones, changer la couleur par emplacement ou utiliser les couleurs les plus proches." width="820" />
  <br /><sub><em>L'écran couleurs du modèle : peindre par zones, changer la couleur par emplacement ou utiliser les couleurs les plus proches.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-asignacion.png" alt="Chaque couleur d'origine du modèle est affectée à un emplacement réel de l'imprimante, zone par zone." width="820" />
  <br /><sub><em>Chaque couleur d'origine du modèle est affectée à un emplacement réel de l'imprimante, zone par zone.</em></sub>
</p>

---

<a id="p4"></a>

## 4. Réglages de la machine, dans le même programme

Module : ![Module: Printers](https://img.shields.io/badge/Module-Printers-11182a?style=flat-square)

Températures de buse et de plateau, vitesse des ventilateurs, rythme d'impression… tout se règle **depuis le module Imprimantes d'Alebrije Slicer**. Pas besoin d'ouvrir Fluidd dans un navigateur ni de toucher l'écran de l'imprimante : vous appuyez sur la valeur cible, vous la modifiez et la machine obéit, avec les valeurs réelles sous les yeux (actuel / cible et l'état de chauffe par couleur).

Vous ajustez ainsi à la volée ce que le matériau ou la pièce réclame —monter un ventilateur, baisser une température— sans quitter le programme où vous tranchez et surveillez. C'est avoir le panneau de contrôle de l'imprimante intégré, au lieu d'être éparpillé sur trois interfaces différentes.

<p align="center">
  <img src="assets/04-ajustes-vivo.png" alt="Module Imprimantes : modifiez les températures (actuel/cible) et la vitesse de chaque ventilateur en direct." width="820" />
  <br /><sub><em>Module Imprimantes : modifiez les températures (actuel/cible) et la vitesse de chaque ventilateur en direct.</em></sub>
</p>

<p align="center">
  <img src="assets/04-ajustes-perfil.png" alt="Et pour le rendre permanent, les réglages du profil d'impression se sauvegardent depuis le trancheur lui-même." width="820" />
  <br /><sub><em>Et pour le rendre permanent, les réglages du profil d'impression se sauvegardent depuis le trancheur lui-même.</em></sub>
</p>

---

<a id="p5"></a>

## 5. Modules Caméras et G-code — voir et comprendre l'impression en cours

Module : ![Module: Cameras](https://img.shields.io/badge/Module-Cameras-11182a?style=flat-square) ![Module: G-code](https://img.shields.io/badge/Module-G--code-11182a?style=flat-square)

**Module Caméras :** la vue en direct de ce qui se passe sur le plateau, avec enregistrement et timelapse, pour voir la vraie impression sans vous lever, à côté des statistiques et températures du travail en cours.

**Module G-code :** une simulation du parcours qui avance **en phase avec l'imprimante**, couche par couche (par exemple « couche 82/245 »), avec les vraies couleurs du G-code, la température actuelle de chaque tête et l'avancement rapporté par la machine. Vous comparez ainsi ce qu'elle *devrait* faire avec ce que la caméra montre qu'elle *fait*.

Ensemble, ils vous offrent ce qui est d'ordinaire réparti entre l'écran de la machine et une application à part : **voir et comprendre l'impression depuis l'endroit même où vous l'avez préparée**.

<p align="center">
  <img src="assets/05-gcode.png" alt="Module G-code : la simulation avance en phase avec l'imprimante, couche 82/245, avec les vraies températures de chaque tête." width="820" />
  <br /><sub><em>Module G-code : la simulation avance en phase avec l'imprimante, couche 82/245, avec les vraies températures de chaque tête.</em></sub>
</p>

<p align="center">
  <img src="assets/05-camara.png" alt="Caméra en direct du travail en cours, avec durées, vitesse, emplacement et consommation estimée." width="820" />
  <br /><sub><em>Caméra en direct du travail en cours, avec durées, vitesse, emplacement et consommation estimée.</em></sub>
</p>

---

<a id="p6"></a>

## 6. Surveillance par intelligence artificielle

Module : ![Module: Cameras](https://img.shields.io/badge/Module-Cameras-11182a?style=flat-square)

> ⚠️ **En développement** — nous ne pouvons pas encore assurer ni garantir un fonctionnement à 100 %.

Alebrije Slicer intègre un système de **surveillance par intelligence artificielle** qui observe la caméra pendant l'impression pour détecter les défaillances —spaghetti, décollement du plateau, bourrages— et vous prévenir avant qu'une impression ratée ne gâche des heures de travail et de matière.

Lors de la configuration, l'assistant vous guide pour calibrer la caméra (cadrage du plateau, points de repère) afin que l'IA dispose d'une bonne base de surveillance. C'est une couche de tranquillité pensée pour les longues impressions sans surveillance. Nous continuons d'affiner sa précision ; c'est pourquoi nous la présentons comme une fonction en évolution et non comme une promesse figée.

<p align="center">
  <img src="assets/06-ia.png" alt="Configuration de la surveillance par IA lors de l'ajout de l'imprimante." width="820" />
  <br /><sub><em>Configuration de la surveillance par IA lors de l'ajout de l'imprimante.</em></sub>
</p>

<p align="center">
  <img src="assets/06-calibracion.png" alt="Calibrage de la caméra réelle pour donner à l'IA une bonne référence du plateau." width="820" />
  <br /><sub><em>Calibrage de la caméra réelle pour donner à l'IA une bonne référence du plateau.</em></sub>
</p>

---

<a id="p7"></a>

## 7. Bobines, inventaire et coûts en temps réel

Module : ![Module: Spools](https://img.shields.io/badge/Module-Spools-11182a?style=flat-square) ![Module: Costs](https://img.shields.io/badge/Module-Costs-11182a?style=flat-square)

Alebrije Slicer tient le compte de **ce qu'il vous reste de filament sur chaque bobine**, d'où elle est montée et à quoi elle a servi : poids restant, pourcentage, valeur de l'inventaire et prix par bobine. Fini de deviner si vous irez au bout de la pièce.

Et pendant que vous imprimez, le module **Coûts calcule en temps réel** ce que ce travail a dépensé —filament, usure, électricité, maintenance— et ce que la machine a dépensé dans le mois. Vous connaissez le coût réel de chaque pièce, pas une estimation au doigt mouillé.

> 🔔 En préparation : un module de **notifications** pour vous alerter des bobines basses, des fins d'impression et des alertes de surveillance.

Peu d'outils du secteur croisent le tranchage avec l'inventaire et la comptabilité ; ici, le *métier* de l'impression —ce que vous avez, ce que vous dépensez, ce que ça coûte— vit dans le même programme que l'impression.

<p align="center">
  <img src="assets/07-bobinas.png" alt="Module Bobines : filament restant par emplacement, poids, pourcentage et valeur de l'inventaire." width="820" />
  <br /><sub><em>Module Bobines : filament restant par emplacement, poids, pourcentage et valeur de l'inventaire.</em></sub>
</p>

<p align="center">
  <img src="assets/07-costos.png" alt="Module Coûts : dépense en direct de l'impression en cours et du mois." width="820" />
  <br /><sub><em>Module Coûts : dépense en direct de l'impression en cours et du mois.</em></sub>
</p>

---

<a id="requisitos"></a>

## 💻 Configuration requise

| | Minimum | Recommandé |
|---|---|---|
| **Système** | Windows 10 (64 bits) | Windows 11 (64 bits) |
| **Processeur** | x64 à 2 cœurs | x64 à 4 cœurs ou plus (tranche plus vite) |
| **Mémoire (RAM)** | 4 Go | 8 Go ou plus |
| **Graphismes** | Compatible OpenGL 3.3 (vue 3D) | Carte dédiée |
| **Espace disque** | ~2 Go libres | — |
| **Téléchargement** | Programme d'installation d'environ 0,95 Go (tout-en-un, hors ligne) | — |
| **Connexion** | Réseau local (Wi-Fi ou Ethernet) pour la Snapmaker U1 | — |

### 📦 Ce qu'il installe sur votre PC

Le programme d'installation est **tout-en-un et fonctionne hors ligne** : rien d'autre à télécharger. Pour que vous sachiez exactement ce qu'il prépare sur votre machine :

**Uniquement si votre PC ne les a pas déjà** (composants système de Windows) :
- **Microsoft Edge WebView2 Runtime** — le moteur qui affiche l'interface.
- **.NET Framework 4.8**
- **Visual C++ Redistributable (x64)**

**Toujours, mais de façon isolée pour Alebrije Slicer** (sans toucher à vos autres programmes ni versions) :
- **Python 3.13**, dans un dossier propre à l'application (ne modifie pas le PATH de Windows ni aucune autre installation de Python).
- Les **bibliothèques** qu'il utilise pour la surveillance (vision par ordinateur et vidéo).
- Le **moteur de tranchage** (Snapmaker Orca) et le **modèle d'intelligence artificielle** de surveillance.

> ℹ️ Si votre PC installe **.NET** pour la première fois, Windows peut demander un redémarrage. Relancez ensuite le programme d'installation et il continuera.

### ▶️ Premier lancement — « Windows a protégé votre ordinateur »

Au premier lancement du programme d'installation, Windows peut afficher un écran bleu **« Windows a protégé votre ordinateur »**. C'est normal : cela vient du fait que le programme n'est pas encore signé numériquement, **et non d'un danger**. Pour continuer :

1. Cliquez sur **Informations complémentaires**.
2. Cliquez sur **Exécuter quand même**.
3. Acceptez l'invite du **Contrôle de compte d'utilisateur (UAC)** et l'installation se poursuit.

<p align="center">
  <img src="assets/smartscreen.png" alt="Passer l'avertissement Windows SmartScreen : Informations complémentaires, puis Exécuter quand même, puis accepter l'UAC." width="820" />
</p>

> Vous ne verrez cet écran qu'au premier lancement. Si votre antivirus signale aussi un éditeur inconnu, autorisez Alebrije Slicer de la même manière.

---

<p align="center"><sub>Alebrije Slicer · Snapmaker U1 · Windows · AGPL-3.0</sub></p>
