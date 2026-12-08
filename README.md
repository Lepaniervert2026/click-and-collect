# Click & Collect - Magasin Fruits & Légumes + Épicerie

Application web complète (PWA installable) pour gérer le Click & Collect.

### Nouvelles fonctionnalités
- **Promo 2 kg** : pour les produits au poids, prix spécial dès 2 kg achetés (affiché et appliqué automatiquement).
- **Suggestions de produits** : dans l'admin, associez des produits complémentaires (ex: fromage → vin). Affichés sur le catalogue et dans le panier (« Vous aimerez aussi »).
- **Import Excel massif** : uploadez un .xlsx pour créer/mettre à jour des dizaines de produits d'un coup (colonnes Nom, Prix_unitaire, Prix_kg, Prix_2kg, Prix_promo, Stock, Unite, Categorie).
- **Infos magasin** : adresse, téléphone, horaires modifiables dans l'admin et visibles par les clients (footer + pages).

Tout le reste (compte client, promos classiques, créneaux, export clients, PWA, stocks…) reste identique.

### Côté client
- Création de compte rapide (nom, email, téléphone, mot de passe)
- Catalogue avec catégories : Fruits, Légumes, Épicerie, Boissons, Fromages, Yaourts
- Section **Promos** en évidence (produits avec prix promo)
- Panier, choix de date et créneau horaire de retrait
- Suivi des commandes et modification/annulation si pas encore prête
- Notification visuelle quand la commande est "prête"
- Installable sur téléphone (PWA : ajouter à l'écran d'accueil)

### Côté administration
- Gestion des produits, stocks, catégories
- Mise en promo (prix promo → apparaît automatiquement en Promos)
- Gestion des commandes (changer statut : en attente → en préparation → **prêt** → retiré)
- Configuration des jours et horaires de retrait
- **Export Excel** des clients (nom, email, téléphone)

## Installation et lancement local

```bash
cd click_and_collect
pip install -r requirements.txt
python app.py
```

Ouvrir http://localhost:5000

**Compte admin par défaut :**
- Email : admin@magasin.fr
- Mot de passe : admin123
**Changez-le immédiatement !**

## Déploiement en ligne

### Option simple (recommandée) : Render.com ou PythonAnywhere ou Railway

1. Créez un compte sur [Render](https://render.com) (gratuit possible)
2. Nouveau Web Service → Connectez un repo Git ou uploadez les fichiers
3. Build command : `pip install -r requirements.txt`
4. Start command : `gunicorn app:app`
5. Ajoutez une variable d'environnement `SECRET_KEY` (générez une clé longue aléatoire)
6. La base SQLite est créée automatiquement. Pour persistance, montez un disque ou passez à PostgreSQL plus tard.

### Sur votre propre serveur (VPS)
- Installez Python 3.10+
- Utilisez nginx + gunicorn
- Certificat SSL (Let's Encrypt) pour HTTPS (obligatoire pour PWA notifications avancées)

## Notifications

Actuellement :
- Le client voit le statut dans "Mes commandes"
- Quand l'admin passe la commande à "prêt", un message apparaît
- Pour de vraies push notifications ou emails/SMS automatiques, il faut ajouter un service (SendGrid, Firebase Cloud Messaging, Twilio...). Le code est prêt à être étendu.

## Personnalisation

- Logo et icône dans `static/images/`
- Produits d'exemple déjà présents (pommes, tomates, fromages, yaourts, vin local, etc.)
- Ajoutez vos photos de produits en mettant des URLs ou en étendant le code pour upload.

## Sécurité

- Changez le SECRET_KEY
- Changez le mot de passe admin
- En production, activez HTTPS
- La base contient emails et téléphones → protégez le fichier clickcollect.db

Bonnes ventes ! 🍎🥕🧀
