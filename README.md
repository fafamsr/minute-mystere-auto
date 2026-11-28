# Minute Mystère — génération automatique

Ce dépôt génère une vidéo TikTok verticale avec un script original assisté par un modèle local, une narration française, des illustrations et des sous-titres.

## Fonctionnement
1. Le workflow sélectionne un sujet depuis `topics.json` et évite les sujets récents grâce à `.script_history.json` (conservé via le cache GitHub Actions).
2. Il recherche des pages Wikipédia en français et récupère leurs extraits.
3. Il fait rédiger un script par Qwen 2.5 3B, exécuté localement sur le runner GitHub Actions via Ollama.
4. Il vérifie la longueur et certains éléments factuels (notamment les nombres) avant de remplacer `script.txt`.
5. Edge TTS produit la narration française : Vivienne pour les exécutions impaires, Remy pour les paires.
6. FFmpeg crée le MP4 1080×1920, les sous-titres, l'ambiance sonore, les visuels Wikimedia Commons, le watermark et la carte finale.
7. Le MP4 et les sources sont déposés dans l'artifact de l'exécution.

## Lancer manuellement
GitHub → dépôt `fafamsr/minute-mystere-auto` → **Actions** → **Minute Mystère — génération automatique** → **Run workflow**.

Le workflow est aussi programmé quotidiennement à 08:00 UTC (09:00 en France en hiver, 10:00 en été). GitHub peut décaler les exécutions programmées.

La banque `topics.json` contient 82 sujets variés (histoire, science, mystères, espace, psychologie et histoires vraies), sélectionnés avec rotation pour limiter les répétitions.

## Fichiers
- `generate_script.py` : recherche documentaire et rédaction assistée locale.
- `topics.json` : banque de sujets et requêtes de recherche.
- `build.py` : narration et rendu vidéo.
- `.github/workflows/generate-video.yml` : orchestration complète.

## Coût et limites
Aucune clé API payante ni abonnement à un service d'IA n'est configuré. Qwen tourne localement sur le runner via Ollama. GitHub Actions pour dépôt public et les services Edge TTS/Wikimedia peuvent néanmoins avoir des limites, des quotas ou des changements de disponibilité. La génération n'est donc pas garantie illimitée ni 100 % sans interruption.

## Qualité et vérification
Le générateur s'appuie sur les extraits Wikipédia et demande au modèle de ne pas inventer. Les vérifications automatiques ne prouvent pas chaque phrase : une relecture avant publication reste recommandée, surtout pour les sujets controversés. Les textes Wikipédia sont réutilisables selon les conditions de licence indiquées sur les pages (notamment CC BY-SA); les images Wikimedia Commons ont leurs propres licences et crédits, fournis dans `credits.txt`. Respecter les conditions propres à chaque fichier et vérifier les attributions avant publication.

## Alternance des voix
- Exécution impaire : `fr-FR-VivienneMultilingualNeural`
- Exécution paire : `fr-FR-RemyMultilingualNeural`

Le compteur de run GitHub détermine l'alternance. Un lancement manuel compte aussi comme une exécution.


## Contrôles V2

La V2 restaure et sauvegarde l’historique des sujets via le cache GitHub Actions, évite les cartes de secours répétitives en réutilisant les visuels disponibles, et vérifie automatiquement que le MP4 final est vertical 1080×1920, possède une piste audio et une durée plausible. Cela améliore la robustesse, mais ne remplace pas le visionnage éditorial : la synchronisation des sous-titres reste estimée par durée et le modèle peut produire des erreurs factuelles.
