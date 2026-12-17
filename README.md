# FaaahBoard 🔊

Soundboard Windows : ton micro + tes sons → une sortie audio virtuelle que Discord utilise comme micro.

```
Ton micro ──┐
            ├──► CABLE Input ══(VB-Cable)══► CABLE Output ──► Discord (entrée)
Sons ───────┤
            └──► Ton casque (pour t'entendre jouer les sons)
```

## 1. Installer la sortie virtuelle (une seule fois)
Windows ne permet pas de créer une carte son virtuelle sans pilote. On utilise **VB-Cable** (gratuit) :
1. Télécharge-le sur https://vb-audio.com/Cable/
2. Décompresse, clic droit sur `VBCABLE_Setup_x64.exe` → **Exécuter en tant qu'administrateur** → Install
3. Redémarre le PC

## 2. Configurer
**Dans FaaahBoard :**
- *Micro (entrée)* : ton vrai micro
- *Sortie virtuelle* : `CABLE Input (VB-Audio Virtual Cable)` (sélectionnée automatiquement)
- *Écoute* : ton casque/tes enceintes
- Clique sur **Appliquer / Démarrer**

**Dans Discord** → Paramètres → Voix et vidéo :
- *Périphérique d'entrée* : `CABLE Output (VB-Audio Virtual Cable)`
- Conseillé : désactive la **suppression de bruit** (Krisp) et règle la sensibilité en manuel, sinon Discord peut couper les sons.

Le son « faaah » : clique sur le bouton **Faaah** et choisis ton fichier (mp3/wav/ogg/flac).
Raccourci global par défaut : **F9** (marche même quand tu es en jeu). Clic droit sur un bouton pour le modifier.

## 3. Mettre le projet sur GitHub (pour les mises à jour)
1. Crée un dépôt **public** sur GitHub, par exemple `FaaahBoard`
2. Dans `src/version.py`, remplace `Tdurigneux/FaaahBoard` par `Tdurigneux/FaaahBoard`
3. (Optionnel) Mets `faaah.mp3` dans le dossier `sounds/` pour qu'il soit intégré à l'exe
4. Envoie le code :
   ```
   git init
   git add .
   git commit -m "Première version"
   git branch -M main
   git remote add origin https://github.com/Tdurigneux/FaaahBoard.git
   git push -u origin main
   ```

## 4. Publier une version
```
git tag v1.0.0
git push origin v1.0.0
```
GitHub compile automatiquement `FaaahBoard.exe` sous Windows (onglet **Actions**, ~3 min) et le publie dans **Releases**. Télécharge-le une première fois et place-le dans un dossier à toi (ex: `Documents\FaaahBoard\`), **pas** dans `Program Files`.

## 5. Mettre à jour
Tu modifies le code, puis :
```
git commit -am "Nouveau truc"
git tag v1.1.0
git push origin main v1.1.0
```
Dans l'app, **Vérifier les mises à jour** → Oui. Elle télécharge la nouvelle version, remplace l'exe et redémarre toute seule. Tes sons et réglages sont conservés (ils sont dans `%APPDATA%\FaaahBoard`).
L'app vérifie aussi en silence au démarrage : le bouton devient vert si une version est dispo.

## Compiler à la main (optionnel)
Avec Python 3.10+ installé : double-clic sur `build.bat` → `dist\FaaahBoard.exe`.
Lancer sans compiler : `pip install -r requirements.txt` puis `python src\main.py`.

## Dépannage
- **Discord n'entend rien** : vérifie que l'app affiche « ● En marche » et que Discord est sur *CABLE Output*.
- **Je m'entends en double** : l'*Écoute* ne doit pas être `CABLE Input`.
- **Windows SmartScreen bloque l'exe** : « Informations complémentaires » → « Exécuter quand même » (normal pour un exe non signé).
- **Son qui grésille** : change de micro et reviens, ou clique sur ↻ puis Démarrer.
