# FetchUrl

Téléchargeur de vidéos simple et rapide. Supporte YouTube, Vimeo, et autres.

## Télécharger l'application

👉 Va dans l'onglet **[Releases](../../releases/latest)** et télécharge `FetchUrl.zip`

## Installation

1. Télécharge `FetchUrl.zip`
2. Extrais le zip où tu veux
3. Double-clique sur `FetchUrl.exe`
4. C'est tout — aucune installation requise

```
FetchUrl/
 ├─ FetchUrl.exe   ← l'application
 └─ bin/           ← ne pas supprimer (yt-dlp, ffmpeg, deno)
```

Le dossier `downloads/` est créé automatiquement au premier téléchargement.

## Utilisation

1. Lance `FetchUrl.exe`
2. Colle le lien d'une vidéo YouTube, Vimeo, etc.
3. Choisis le format : **Vidéo MP4** ou **Audio MP3**
4. Clique sur **Télécharger** ou appuie sur **Entrée**
5. Le fichier `.mp4` ou `.mp3` apparaît dans le dossier `downloads/`

### Vidéos avec limite d'âge (« Sign in to confirm your age »)

YouTube exige d'être connecté pour ces vidéos. Dans le menu **Cookies**, choisis un navigateur où tu es connecté à YouTube :

- **Firefox** : le plus fiable.
- **Chrome / Edge / Brave** : ferme complètement le navigateur avant de lancer le téléchargement. Les versions récentes chiffrent leurs cookies et yt-dlp peut ne pas réussir à les lire ; dans ce cas, utilise Firefox ou un fichier cookies.
- **Fichier cookies.txt…** : exporte tes cookies YouTube avec une extension comme *Get cookies.txt LOCALLY*, puis sélectionne le fichier.

## Mettre à jour l'application

1. Va dans l'onglet **[Releases](../../releases/latest)**
2. Télécharge le nouveau `FetchUrl.exe`
3. Remplace l'ancien `FetchUrl.exe` par le nouveau
4. Le dossier `bin/` ne change pas, tu le gardes

> Si ton dossier `bin/` ne contient pas `deno.exe` (versions antérieures), retélécharge le zip complet : YouTube en a besoin.

## Publier une nouvelle version (développeur)

1. Sur GitHub : **Releases → Draft a new release**
2. Crée un nouveau tag (ex : `v1.3.0`), écris les notes, clique sur **Publish release**
3. GitHub Actions compile `FetchUrl.exe` sur Windows, prépare `FetchUrl.zip` (avec yt-dlp, ffmpeg et deno) et les ajoute à la release (environ 5 minutes, suivi dans l'onglet **Actions**)

## Sites supportés

YouTube, Vimeo, Dailymotion, Twitter/X, Instagram, Facebook, et [des centaines d'autres](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).

## Formats

- Vidéo : MP4, qualité maximale (jusqu'à 1080p)
- Audio : MP3, meilleure qualité (VBR ~245 kb/s)
- Métadonnées et miniature intégrées automatiquement
