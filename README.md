# Minute Mystère — génération automatique V4

Ce dépôt prépare automatiquement des vidéos verticales en français pour **Minute Mystère**. La génération est automatisée ; **la publication sur TikTok reste manuelle**.

## Fonctionnement
1. Le générateur choisit un sujet dans `topics.json` et consulte l'historique pour limiter les répétitions.
2. Il recherche des pages et extraits sur Wikipédia en français.
3. Qwen 2.5 3B, exécuté avec Ollama dans le runner GitHub Actions, rédige une narration à partir des extraits.
4. Des contrôles vérifient notamment la longueur et la présence des nombres dans les extraits. Ces contrôles ne constituent pas une vérification factuelle exhaustive.
5. Le script est organisé avec une accroche en premier, la signature « Une minute pour découvrir l’incroyable. », le récit, puis « Bienvenue dans Minute Mystère. ».
6. Edge TTS produit une voix française alternée entre Vivienne et Remy.
7. FFmpeg crée une vidéo 1080 × 1920 avec narration, sous-titres, visuels, watermark discret et carte finale.
8. Le workflow vérifie le fichier vidéo et publie un artifact téléchargeable dans l'exécution GitHub Actions.

## Fréquence
Le workflow est programmé deux fois par jour à **08:00 et 17:00 UTC** :
- France métropolitaine en hiver : environ 09:00 et 18:00.
- France métropolitaine en été : environ 10:00 et 19:00.

GitHub Actions peut retarder ou omettre une exécution programmée. Un lancement manuel reste possible depuis **GitHub → Actions → Minute Mystère — génération automatique → Run workflow**.

## Fichiers principaux
- `generate_script.py` : recherche documentaire, rédaction et structure éditoriale.
- `topics.json` : banque de sujets.
- `build.py` : narration et rendu vidéo.
- `.github/workflows/generate-video.yml` : orchestration complète.
- `minute-mystere-logo.jpg` : logo original du projet.

## Coût et limites
Aucune clé API payante n'est configurée. Le modèle Qwen est lancé dans le runner GitHub Actions via Ollama. GitHub Actions, Edge TTS et Wikimedia peuvent toutefois appliquer des limites, quotas ou changements de disponibilité : une utilisation gratuite et illimitée ne peut pas être garantie.

## Vérification éditoriale indispensable
Les scripts sont assistés par un modèle et reposent sur les extraits trouvés. La validation automatique est limitée : elle ne prouve pas chaque affirmation, ne garantit pas l'absence d'erreur et ne remplace pas la consultation des sources. **Relis le script et les sources avant toute publication.**

Les images de Wikimedia Commons ont des licences individuelles. Consulte `credits.txt` et respecte les conditions d'attribution de chaque fichier avant publication. Le fichier `script_sources.txt` récapitule les pages utilisées.

## Voix
- Runs impairs : `fr-FR-VivienneMultilingualNeural`.
- Runs pairs : `fr-FR-RemyMultilingualNeural`.

Le compteur d'exécution GitHub détermine l'alternance ; un lancement manuel compte aussi comme une exécution.

## Limites techniques connues
- Le minutage des sous-titres est estimé à partir du texte et de la durée audio ; il ne s'agit pas d'un alignement mot à mot.
- Les visuels sont sélectionnés automatiquement à partir de recherches Wikimedia et peuvent ne pas illustrer parfaitement chaque phrase. Vérifie le rendu avant publication.
- Le contrôle qualité vérifie la présence, le format et la durée du MP4, mais ne juge pas la qualité éditoriale ou esthétique.
- Le workflow complet doit encore être exécuté dans ton dépôt GitHub pour confirmer son bon fonctionnement sur ton compte.
