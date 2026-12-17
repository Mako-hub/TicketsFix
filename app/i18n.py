"""Backend localization for ES, EN, IT and DE (emails, verification page, defaults, auth)."""

from __future__ import annotations

from fastapi import Request

SUPPORTED = ("es", "en", "fr", "it", "de")
DEFAULT_LANG = "es"


def pick_lang(header: str | None = None, explicit: str | None = None) -> str:
    if explicit:
        code = explicit.strip().lower().split("-")[0]
        if code in SUPPORTED:
            return code
    if header:
        for part in header.split(","):
            code = part.split(";")[0].strip().lower().split("-")[0]
            if code in SUPPORTED:
                return code
    return DEFAULT_LANG


def request_lang(request: Request | None) -> str:
    if request is None:
        return DEFAULT_LANG
    return pick_lang(request.headers.get("accept-language"))


DEFAULT_CATEGORIES: dict[str, list[tuple[str, str, str, int]]] = {
    "es": [
        ("Técnico", "Incidencias y errores del producto", "#6366f1", 1),
        ("Facturación", "Cobros, facturas y reembolsos", "#10b981", 2),
        ("Cuenta y acceso", "Usuarios, permisos y seguridad", "#f97316", 3),
        ("Solicitud de función", "Ideas y mejoras para el producto", "#8b5cf6", 4),
        ("Consulta general", "Dudas comerciales y de uso", "#0ea5e9", 5),
    ],
    "en": [
        ("Technical", "Product bugs and technical incidents", "#6366f1", 1),
        ("Billing", "Charges, invoices and refunds", "#10b981", 2),
        ("Account & access", "Users, permissions and security", "#f97316", 3),
        ("Feature request", "Product ideas and improvements", "#8b5cf6", 4),
        ("General inquiry", "Usage and sales questions", "#0ea5e9", 5),
    ],
    "fr": [
        ("Technique", "Incidents et bugs du produit", "#6366f1", 1),
        ("Facturation", "Paiements, factures et remboursements", "#10b981", 2),
        ("Compte et accès", "Utilisateurs, permissions et sécurité", "#f97316", 3),
        ("Demande de fonctionnalité", "Idées et améliorations du produit", "#8b5cf6", 4),
        ("Question générale", "Questions commerciales et d'utilisation", "#0ea5e9", 5),
    ],
    "it": [
        ("Tecnico", "Incidenti e bug del prodotto", "#6366f1", 1),
        ("Fatturazione", "Addebiti, fatture e rimborsi", "#10b981", 2),
        ("Account e accessi", "Utenti, permessi e sicurezza", "#f97316", 3),
        ("Richiesta funzione", "Idee e miglioramenti del prodotto", "#8b5cf6", 4),
        ("Richiesta generale", "Domande commerciali e di utilizzo", "#0ea5e9", 5),
    ],
    "de": [
        ("Technik", "Störungen und Produktfehler", "#6366f1", 1),
        ("Abrechnung", "Zahlungen, Rechnungen und Erstattungen", "#10b981", 2),
        ("Konto & Zugriff", "Benutzer, Berechtigungen und Sicherheit", "#f97316", 3),
        ("Funktionswunsch", "Ideen und Produktverbesserungen", "#8b5cf6", 4),
        ("Allgemeine Anfrage", "Fragen zu Nutzung und Tarifen", "#0ea5e9", 5),
    ],
}

DEFAULT_POLICIES: dict[str, dict[str, tuple[str, int, int]]] = {
    "es": {
        "urgent": ("Urgente", 30, 240),
        "high": ("Alta", 120, 1440),
        "normal": ("Normal", 480, 2880),
        "low": ("Baja", 1440, 7200),
    },
    "en": {
        "urgent": ("Urgent", 30, 240),
        "high": ("High", 120, 1440),
        "normal": ("Normal", 480, 2880),
        "low": ("Low", 1440, 7200),
    },
    "fr": {
        "urgent": ("Urgente", 30, 240),
        "high": ("Haute", 120, 1440),
        "normal": ("Normale", 480, 2880),
        "low": ("Basse", 1440, 7200),
    },
    "it": {
        "urgent": ("Urgente", 30, 240),
        "high": ("Alta", 120, 1440),
        "normal": ("Normale", 480, 2880),
        "low": ("Bassa", 1440, 7200),
    },
    "de": {
        "urgent": ("Dringend", 30, 240),
        "high": ("Hoch", 120, 1440),
        "normal": ("Normal", 480, 2880),
        "low": ("Niedrig", 1440, 7200),
    },
}

ROLE_LABELS: dict[str, dict[str, str]] = {
    "es": {"admin": "Administrador", "agent": "Agente de soporte", "requester": "Solicitante"},
    "en": {"admin": "Administrator", "agent": "Support agent", "requester": "Requester"},
    "fr": {"admin": "Administrateur", "agent": "Agent de support", "requester": "Demandeur"},
    "it": {"admin": "Amministratore", "agent": "Agente di supporto", "requester": "Richiedente"},
    "de": {"admin": "Administrator", "agent": "Support-Agent", "requester": "Antragsteller"},
}

STATUS_LABELS: dict[str, dict[str, str]] = {
    "es": {"open": "Abierto", "in_progress": "En progreso", "waiting": "En espera", "resolved": "Resuelto", "closed": "Cerrado"},
    "en": {"open": "Open", "in_progress": "In progress", "waiting": "Waiting", "resolved": "Resolved", "closed": "Closed"},
    "fr": {"open": "Ouvert", "in_progress": "En cours", "waiting": "En attente", "resolved": "Résolu", "closed": "Fermé"},
    "it": {"open": "Aperto", "in_progress": "In corso", "waiting": "In attesa", "resolved": "Risolto", "closed": "Chiuso"},
    "de": {"open": "Offen", "in_progress": "In Bearbeitung", "waiting": "Wartend", "resolved": "Gelöst", "closed": "Geschlossen"},
}


def status_label(lang: str, status: str) -> str:
    code = pick_lang(explicit=lang)
    return STATUS_LABELS.get(code, STATUS_LABELS["es"]).get(status, status)

STRINGS: dict[str, dict[str, str]] = {
    "es": {
        "verify_subject": "Confirma tu cuenta en {app}",
        "verify_body": (
            "Hola {name},\n\n"
            "Confirma tu cuenta en {app}{workspace} abriendo este enlace:\n\n"
            "{link}\n\n"
            "El enlace caduca en {hours} horas y solo puede usarse una vez.\n\n"
            "Si no creaste esta cuenta, ignora este mensaje.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_workspace": " para «{company}»",
        "invite_subject": "Acceso a {company} en {app}",
        "invite_body": (
            "Hola {name},\n\n"
            "Te han añadido al espacio de soporte de «{company}» en {app} "
            "con el rol de {role}.\n\n"
            "Puedes entrar en {url} con tu correo ({email}) y la contraseña "
            "que te compartió tu administrador.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_invalid_title": "Enlace no válido",
        "verify_invalid_msg": "Este enlace no existe o ya se usó. Pide uno nuevo desde la pantalla de acceso.",
        "verify_expired_title": "Enlace caducado",
        "verify_expired_msg": "El enlace venció. Entra y pulsa «Reenviar correo» para recibir uno nuevo.",
        "verify_ok_title": "Correo confirmado",
        "verify_ok_msg": "Tu cuenta está activa. Ya puedes iniciar sesión con tu email y contraseña.",
        "verify_back": "Volver al acceso",
        "verify_enter": "Entrar ahora",
        "err_reg_closed": "El registro está cerrado.",
        "err_rate_limit": "Demasiados intentos. Espera unos minutos antes de reintentar.",
        "err_email_exists": "Ese email ya tiene cuenta. Inicia sesión.",
        "err_bad_creds": "Email o contraseña incorrectos",
        "err_unverified": "Confirma tu correo antes de entrar. Revisa el enlace que te enviamos.",
        "err_company_suspended": "El acceso de esta empresa está suspendido. Contacta con soporte.",
        "reset_subject": "Restablece tu contraseña en {app}",
        "reset_body": (
            "Hola {name},\n\n"
            "Recibimos una solicitud para restablecer tu contraseña en {app}. "
            "Abre este enlace para elegir una nueva:\n\n"
            "{link}\n\n"
            "El enlace caduca en 1 hora y solo puede usarse una vez.\n\n"
            "Si no pediste este cambio, ignora este mensaje.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "err_reset_invalid": "Este enlace no es válido o ya fue usado. Solicita uno nuevo.",
        "err_reset_expired": "El enlace caducó. Solicita un nuevo correo de recuperación.",
        "err_cur_pass_wrong": "La contraseña actual no es correcta",
        "err_pass_same": "La nueva contraseña debe ser diferente",
        "err_join_closed": "Esta empresa no permite registro público de clientes.",
        "invite_link_subject": "Invitación a {company} en {app}",
        "invite_link_body": (
            "Hola {name},\n\n"
            "Te han invitado al espacio de soporte de «{company}» en {app} "
            "con el rol de {role}.\n\n"
            "Abre este enlace para elegir tu contraseña y empezar:\n\n"
            "{link}\n\n"
            "El enlace caduca en 48 horas y solo puede usarse una vez.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "mail_ticket_created_subj": "[{ref}] Hemos recibido tu solicitud",
        "mail_ticket_created_body": (
            "Hola {name},\n\nHemos registrado tu ticket {ref}: {subject}.\n"
            "Puedes seguir su estado en {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_intake_subj": "[{ref}] Hemos recibido tu consulta",
        "mail_intake_body": (
            "Hola {name},\n\nHemos registrado tu consulta con la referencia {ref}: {subject}.\n"
            "Nuestro equipo la revisará y te responderá por correo a esta dirección.\n\n"
            "— {company}"
        ),
        "mail_ticket_assigned_subj": "[{ref}] Ticket asignado",
        "mail_ticket_assigned_body": (
            "Hola {name},\n\nSe te ha asignado el ticket {ref}: {subject}.\n"
            "Ver ticket: {url}/#/tickets/{ticket_id}\n\n— {app}"
        ),
        "mail_ticket_status_subj": "[{ref}] Actualización de estado: {status}",
        "mail_ticket_status_body": (
            "Hola {name},\n\nEl ticket {ref} ({subject}) ahora está en estado «{status}».\n"
            "Ver ticket: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_ticket_reply_subj": "[{ref}] Nueva respuesta",
        "mail_ticket_reply_body": (
            "Hola {name},\n\nHay una nueva respuesta en tu ticket {ref} ({subject}).\n"
            "Ver conversación: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "notif_ticket_created": "Nuevo ticket {ref}: {subject}",
        "notif_ticket_assigned": "Se te ha asignado el ticket {ref}: {subject}",
        "notif_ticket_status": "Tu ticket {ref} pasó a estado «{status}»",
        "notif_ticket_internal": "Nota interna en {ref}",
        "notif_ticket_reply": "Nueva respuesta en tu ticket {ref}",
        "notif_ticket_req_reply": "{actor} respondió en {ref}",
    },
    "en": {
        "verify_subject": "Confirm your {app} account",
        "verify_body": (
            "Hi {name},\n\n"
            "Confirm your {app} account{workspace} by opening this link:\n\n"
            "{link}\n\n"
            "This link expires in {hours} hours and can only be used once.\n\n"
            "If you didn't create this account, you can ignore this email.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_workspace": " for “{company}”",
        "invite_subject": "Access to {company} on {app}",
        "invite_body": (
            "Hi {name},\n\n"
            "You have been added to the support workspace for “{company}” on {app} "
            "as {role}.\n\n"
            "Sign in at {url} with your email ({email}) and the password "
            "shared by your administrator.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_invalid_title": "Invalid link",
        "verify_invalid_msg": "This link does not exist or has already been used. Request a new one from the sign-in screen.",
        "verify_expired_title": "Link expired",
        "verify_expired_msg": "This link has expired. Go to sign in and click “Resend confirmation email”.",
        "verify_ok_title": "Email confirmed",
        "verify_ok_msg": "Your account is active. You can now sign in with your email and password.",
        "verify_back": "Back to sign in",
        "verify_enter": "Sign in now",
        "err_reg_closed": "Registration is currently closed.",
        "err_rate_limit": "Too many attempts. Please wait a few minutes and try again.",
        "err_email_exists": "An account with that email already exists. Please sign in.",
        "err_bad_creds": "Incorrect email or password",
        "err_unverified": "Please confirm your email before signing in. Check the link we sent you.",
        "err_company_suspended": "This company's access is suspended. Contact support.",
        "reset_subject": "Reset your {app} password",
        "reset_body": (
            "Hi {name},\n\n"
            "We received a request to reset your password on {app}. "
            "Open this link to choose a new one:\n\n"
            "{link}\n\n"
            "This link expires in 1 hour and can only be used once.\n\n"
            "If you did not request this, you can ignore this email.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "err_reset_invalid": "This link is invalid or has already been used. Request a new one.",
        "err_reset_expired": "This link has expired. Please request a new reset email.",
        "err_cur_pass_wrong": "Current password is incorrect",
        "err_pass_same": "New password must be different",
        "err_join_closed": "This company does not allow public client registration.",
        "invite_link_subject": "Invitation to {company} on {app}",
        "invite_link_body": (
            "Hi {name},\n\n"
            "You have been invited to the support workspace for “{company}” on {app} "
            "as {role}.\n\n"
            "Open this link to choose your password and get started:\n\n"
            "{link}\n\n"
            "This link expires in 48 hours and can only be used once.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "mail_ticket_created_subj": "[{ref}] We received your request",
        "mail_ticket_created_body": (
            "Hi {name},\n\nWe logged your ticket {ref}: {subject}.\n"
            "Track its progress at {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_intake_subj": "[{ref}] We received your inquiry",
        "mail_intake_body": (
            "Hi {name},\n\nWe logged your inquiry with reference {ref}: {subject}.\n"
            "Our team will review it and reply to you by email at this address.\n\n"
            "— {company}"
        ),
        "mail_ticket_assigned_subj": "[{ref}] Ticket assigned",
        "mail_ticket_assigned_body": (
            "Hi {name},\n\nTicket {ref} has been assigned to you: {subject}.\n"
            "View ticket: {url}/#/tickets/{ticket_id}\n\n— {app}"
        ),
        "mail_ticket_status_subj": "[{ref}] Status update: {status}",
        "mail_ticket_status_body": (
            "Hi {name},\n\nTicket {ref} ({subject}) is now “{status}”.\n"
            "View ticket: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_ticket_reply_subj": "[{ref}] New reply",
        "mail_ticket_reply_body": (
            "Hi {name},\n\nThere is a new reply on your ticket {ref} ({subject}).\n"
            "View conversation: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "notif_ticket_created": "New ticket {ref}: {subject}",
        "notif_ticket_assigned": "Ticket {ref} assigned to you: {subject}",
        "notif_ticket_status": "Your ticket {ref} is now “{status}”",
        "notif_ticket_internal": "Internal note on {ref}",
        "notif_ticket_reply": "New reply on your ticket {ref}",
        "notif_ticket_req_reply": "{actor} replied on {ref}",
    },
    "fr": {
        "verify_subject": "Confirmez votre compte {app}",
        "verify_body": (
            "Bonjour {name},\n\n"
            "Confirmez votre compte {app}{workspace} en ouvrant ce lien :\n\n"
            "{link}\n\n"
            "Ce lien expire dans {hours} heures et ne peut être utilisé qu'une seule fois.\n\n"
            "Si vous n'avez pas créé ce compte, ignorez ce message.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_workspace": " pour « {company} »",
        "invite_subject": "Accès à {company} sur {app}",
        "invite_body": (
            "Bonjour {name},\n\n"
            "Vous avez été ajouté à l'espace de support de « {company} » sur {app} "
            "avec le rôle de {role}.\n\n"
            "Connectez-vous sur {url} avec votre e-mail ({email}) et le mot de passe "
            "communiqué par votre administrateur.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_invalid_title": "Lien invalide",
        "verify_invalid_msg": "Ce lien n'existe pas ou a déjà été utilisé. Demandez-en un nouveau depuis l'écran de connexion.",
        "verify_expired_title": "Lien expiré",
        "verify_expired_msg": "Ce lien a expiré. Allez sur la page de connexion et cliquez sur « Renvoyer l'e-mail de confirmation ».",
        "verify_ok_title": "E-mail confirmé",
        "verify_ok_msg": "Votre compte est actif. Vous pouvez maintenant vous connecter avec votre e-mail et votre mot de passe.",
        "verify_back": "Retour à la connexion",
        "verify_enter": "Se connecter maintenant",
        "err_reg_closed": "L'inscription est actuellement fermée.",
        "err_rate_limit": "Trop de tentatives. Veuillez patienter quelques minutes.",
        "err_email_exists": "Un compte existe déjà avec cet e-mail. Veuillez vous connecter.",
        "err_bad_creds": "E-mail ou mot de passe incorrect",
        "err_unverified": "Veuillez confirmer votre e-mail avant de vous connecter. Vérifiez le lien envoyé.",
        "err_company_suspended": "L'accès de cette entreprise est suspendu. Contactez le support.",
        "reset_subject": "Réinitialisez votre mot de passe {app}",
        "reset_body": (
            "Bonjour {name},\n\n"
            "Nous avons reçu une demande de réinitialisation de mot de passe sur {app}. "
            "Ouvrez ce lien pour en choisir un nouveau :\n\n"
            "{link}\n\n"
            "Ce lien expire dans 1 heure et ne peut être utilisé qu'une seule fois.\n\n"
            "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "err_reset_invalid": "Ce lien n'est pas valide ou a déjà été utilisé. Demandez-en un nouveau.",
        "err_reset_expired": "Ce lien a expiré. Veuillez demander un nouvel e-mail de réinitialisation.",
        "err_cur_pass_wrong": "Le mot de passe actuel est incorrect",
        "err_pass_same": "Le nouveau mot de passe doit être différent",
        "err_join_closed": "Cette entreprise n'autorise pas l'inscription publique de clients.",
        "invite_link_subject": "Invitation à {company} sur {app}",
        "invite_link_body": (
            "Bonjour {name},\n\n"
            "Vous avez été invité à l'espace de support de « {company} » sur {app} "
            "avec le rôle de {role}.\n\n"
            "Ouvrez ce lien pour choisir votre mot de passe et commencer :\n\n"
            "{link}\n\n"
            "Ce lien expire dans 48 heures et ne peut être utilisé qu'une seule fois.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "mail_ticket_created_subj": "[{ref}] Nous avons bien reçu votre demande",
        "mail_ticket_created_body": (
            "Bonjour {name},\n\nVotre ticket {ref} a été enregistré : {subject}.\n"
            "Suivez son avancement sur {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_intake_subj": "[{ref}] Nous avons reçu votre demande",
        "mail_intake_body": (
            "Bonjour {name},\n\nVotre demande a été enregistrée sous la référence {ref} : {subject}.\n"
            "Notre équipe l'examinera et vous répondra par e-mail à cette adresse.\n\n"
            "— {company}"
        ),
        "mail_ticket_assigned_subj": "[{ref}] Ticket assigné",
        "mail_ticket_assigned_body": (
            "Bonjour {name},\n\nLe ticket {ref} vous a été assigné : {subject}.\n"
            "Voir le ticket : {url}/#/tickets/{ticket_id}\n\n— {app}"
        ),
        "mail_ticket_status_subj": "[{ref}] Mise à jour du statut : {status}",
        "mail_ticket_status_body": (
            "Bonjour {name},\n\nLe ticket {ref} ({subject}) est désormais « {status} ».\n"
            "Voir le ticket : {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_ticket_reply_subj": "[{ref}] Nouvelle réponse",
        "mail_ticket_reply_body": (
            "Bonjour {name},\n\nUne nouvelle réponse a été ajoutée à votre ticket {ref} ({subject}).\n"
            "Voir la conversation : {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "notif_ticket_created": "Nouveau ticket {ref} : {subject}",
        "notif_ticket_assigned": "Ticket {ref} assigné à vous : {subject}",
        "notif_ticket_status": "Votre ticket {ref} est passé à « {status} »",
        "notif_ticket_internal": "Note interne sur {ref}",
        "notif_ticket_reply": "Nouvelle réponse sur votre ticket {ref}",
        "notif_ticket_req_reply": "{actor} a répondu sur {ref}",
    },
    "it": {
        "verify_subject": "Conferma il tuo account {app}",
        "verify_body": (
            "Ciao {name},\n\n"
            "Conferma il tuo account su {app}{workspace} aprendo questo link:\n\n"
            "{link}\n\n"
            "Il link scade tra {hours} ore e può essere usato una sola volta.\n\n"
            "Se non hai creato tu questo account, ignora questo messaggio.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_workspace": " per «{company}»",
        "invite_subject": "Accesso a {company} su {app}",
        "invite_body": (
            "Ciao {name},\n\n"
            "Sei stato aggiunto allo spazio di supporto di «{company}» su {app} "
            "con il ruolo di {role}.\n\n"
            "Accedi su {url} con la tua email ({email}) e la password "
            "fornita dal tuo amministratore.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_invalid_title": "Link non valido",
        "verify_invalid_msg": "Questo link non esiste o è già stato utilizzato. Richiedine uno nuovo dalla schermata di accesso.",
        "verify_expired_title": "Link scaduto",
        "verify_expired_msg": "Il link è scaduto. Vai all'accesso e clicca su «Invia di nuovo l'email di conferma».",
        "verify_ok_title": "Email confermata",
        "verify_ok_msg": "Il tuo account è attivo. Ora puoi accedere con email e password.",
        "verify_back": "Torna all'accesso",
        "verify_enter": "Accedi ora",
        "err_reg_closed": "La registrazione è chiusa.",
        "err_rate_limit": "Troppi tentativi. Attendi qualche minuto prima di riprovare.",
        "err_email_exists": "Esiste già un account con questa email. Accedi.",
        "err_bad_creds": "Email o password errati",
        "err_unverified": "Conferma la tua email prima di accedere. Controlla il link che ti abbiamo inviato.",
        "err_company_suspended": "L'accesso di questa azienda è sospeso. Contatta il supporto.",
        "reset_subject": "Reimposta la tua password su {app}",
        "reset_body": (
            "Ciao {name},\n\n"
            "Abbiamo ricevuto una richiesta per reimpostare la tua password su {app}. "
            "Apri questo link per sceglierne una nuova:\n\n"
            "{link}\n\n"
            "Il link scade tra 1 ora e può essere usato una sola volta.\n\n"
            "Se non hai richiesto questa modifica, ignora questo messaggio.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "err_reset_invalid": "Questo link non è valido o è già stato utilizzato. Richiedine uno nuovo.",
        "err_reset_expired": "Il link è scaduto. Richiedi una nuova email di recupero.",
        "err_cur_pass_wrong": "La password attuale non è corretta",
        "err_pass_same": "La nuova password deve essere diversa",
        "err_join_closed": "Questa azienda non consente la registrazione pubblica dei clienti.",
        "invite_link_subject": "Invito a {company} su {app}",
        "invite_link_body": (
            "Ciao {name},\n\n"
            "Sei stato invitato nello spazio di supporto di «{company}» su {app} "
            "con il ruolo di {role}.\n\n"
            "Apri questo link per scegliere la tua password e iniziare:\n\n"
            "{link}\n\n"
            "Il link scade tra 48 ore e può essere usato una sola volta.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "mail_ticket_created_subj": "[{ref}] Abbiamo ricevuto la tua richiesta",
        "mail_ticket_created_body": (
            "Ciao {name},\n\nAbbiamo registrato il tuo ticket {ref}: {subject}.\n"
            "Segui lo stato su {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_intake_subj": "[{ref}] Abbiamo ricevuto la tua richiesta",
        "mail_intake_body": (
            "Ciao {name},\n\nAbbiamo registrato la tua richiesta con riferimento {ref}: {subject}.\n"
            "Il nostro team la esaminerà e ti risponderà via email a questo indirizzo.\n\n"
            "— {company}"
        ),
        "mail_ticket_assigned_subj": "[{ref}] Ticket assegnato",
        "mail_ticket_assigned_body": (
            "Ciao {name},\n\nTi è stato assegnato il ticket {ref}: {subject}.\n"
            "Apri ticket: {url}/#/tickets/{ticket_id}\n\n— {app}"
        ),
        "mail_ticket_status_subj": "[{ref}] Aggiornamento stato: {status}",
        "mail_ticket_status_body": (
            "Ciao {name},\n\nIl ticket {ref} ({subject}) è ora «{status}».\n"
            "Apri ticket: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_ticket_reply_subj": "[{ref}] Nuova risposta",
        "mail_ticket_reply_body": (
            "Ciao {name},\n\nC'è una nuova risposta sul tuo ticket {ref} ({subject}).\n"
            "Apri conversazione: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "notif_ticket_created": "Nuovo ticket {ref}: {subject}",
        "notif_ticket_assigned": "Ti è stato assegnato il ticket {ref}: {subject}",
        "notif_ticket_status": "Il tuo ticket {ref} è ora «{status}»",
        "notif_ticket_internal": "Nota interna su {ref}",
        "notif_ticket_reply": "Nuova risposta sul tuo ticket {ref}",
        "notif_ticket_req_reply": "{actor} ha risposto su {ref}",
    },
    "de": {
        "verify_subject": "Bestätige dein {app}-Konto",
        "verify_body": (
            "Hallo {name},\n\n"
            "Bestätige dein Konto bei {app}{workspace} über diesen Link:\n\n"
            "{link}\n\n"
            "Der Link ist {hours} Stunden gültig und kann nur einmal verwendet werden.\n\n"
            "Wenn du dieses Konto nicht erstellt hast, ignoriere diese Nachricht.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_workspace": " für „{company}“",
        "invite_subject": "Zugang zu {company} bei {app}",
        "invite_body": (
            "Hallo {name},\n\n"
            "Du wurdest dem Support-Bereich von „{company}“ bei {app} "
            "als {role} hinzugefügt.\n\n"
            "Melde dich unter {url} mit deiner E-Mail ({email}) und dem Passwort an, "
            "das dein Administrator dir gegeben hat.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "verify_invalid_title": "Ungültiger Link",
        "verify_invalid_msg": "Dieser Link existiert nicht oder wurde bereits verwendet. Fordere auf der Anmeldeseite einen neuen an.",
        "verify_expired_title": "Link abgelaufen",
        "verify_expired_msg": "Der Link ist abgelaufen. Melde dich an und klicke auf „Bestätigungs-E-Mail erneut senden“.",
        "verify_ok_title": "E-Mail bestätigt",
        "verify_ok_msg": "Dein Konto ist aktiv. Du kannst dich jetzt mit E-Mail und Passwort anmelden.",
        "verify_back": "Zurück zur Anmeldung",
        "verify_enter": "Jetzt anmelden",
        "err_reg_closed": "Die Registrierung ist geschlossen.",
        "err_rate_limit": "Zu viele Versuche. Bitte warte einige Minuten.",
        "err_email_exists": "Für diese E-Mail existiert bereits ein Konto. Bitte melde dich an.",
        "err_bad_creds": "E-Mail oder Passwort falsch",
        "err_unverified": "Bitte bestätige deine E-Mail vor der Anmeldung. Prüfe den gesendeten Link.",
        "err_company_suspended": "Der Zugang dieses Unternehmens ist gesperrt. Kontaktiere den Support.",
        "reset_subject": "Setze dein {app}-Passwort zurück",
        "reset_body": (
            "Hallo {name},\n\n"
            "Wir haben eine Anfrage zum Zurücksetzen deines Passworts bei {app} erhalten. "
            "Öffne diesen Link, um ein neues zu wählen:\n\n"
            "{link}\n\n"
            "Der Link ist 1 Stunde gültig und kann nur einmal verwendet werden.\n\n"
            "Wenn du diese Änderung nicht angefordert hast, ignoriere diese Nachricht.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "err_reset_invalid": "Dieser Link ist ungültig oder wurde bereits verwendet. Fordere einen neuen an.",
        "err_reset_expired": "Der Link ist abgelaufen. Bitte fordere eine neue E-Mail an.",
        "err_cur_pass_wrong": "Das aktuelle Passwort ist nicht korrekt",
        "err_pass_same": "Das neue Passwort muss anders sein",
        "err_join_closed": "Dieses Unternehmen erlaubt keine öffentliche Kundenregistrierung.",
        "invite_link_subject": "Einladung zu {company} bei {app}",
        "invite_link_body": (
            "Hallo {name},\n\n"
            "Du wurdest in den Support-Bereich von „{company}“ bei {app} "
            "als {role} eingeladen.\n\n"
            "Öffne diesen Link, um dein Passwort zu wählen und loszulegen:\n\n"
            "{link}\n\n"
            "Der Link ist 48 Stunden gültig und kann nur einmal verwendet werden.\n\n"
            "— {app} · makotech.ch\n"
        ),
        "mail_ticket_created_subj": "[{ref}] Wir haben deine Anfrage erhalten",
        "mail_ticket_created_body": (
            "Hallo {name},\n\nWir haben dein Ticket {ref} erfasst: {subject}.\n"
            "Status verfolgen: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_intake_subj": "[{ref}] Wir haben deine Anfrage erhalten",
        "mail_intake_body": (
            "Hallo {name},\n\nWir haben deine Anfrage unter der Referenz {ref} erfasst: {subject}.\n"
            "Unser Team prüft sie und antwortet dir per E-Mail an diese Adresse.\n\n"
            "— {company}"
        ),
        "mail_ticket_assigned_subj": "[{ref}] Ticket zugewiesen",
        "mail_ticket_assigned_body": (
            "Hallo {name},\n\nDir wurde das Ticket {ref} zugewiesen: {subject}.\n"
            "Ticket ansehen: {url}/#/tickets/{ticket_id}\n\n— {app}"
        ),
        "mail_ticket_status_subj": "[{ref}] Status-Update: {status}",
        "mail_ticket_status_body": (
            "Hallo {name},\n\nTicket {ref} ({subject}) hat jetzt den Status „{status}“.\n"
            "Ticket ansehen: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "mail_ticket_reply_subj": "[{ref}] Neue Antwort",
        "mail_ticket_reply_body": (
            "Hallo {name},\n\nEs gibt eine neue Antwort zu deinem Ticket {ref} ({subject}).\n"
            "Unterhaltung ansehen: {url}/#/tickets/{ticket_id}\n\n— {company}"
        ),
        "notif_ticket_created": "Neues Ticket {ref}: {subject}",
        "notif_ticket_assigned": "Ticket {ref} dir zugewiesen: {subject}",
        "notif_ticket_status": "Dein Ticket {ref} hat jetzt den Status „{status}“",
        "notif_ticket_internal": "Interne Notiz in {ref}",
        "notif_ticket_reply": "Neue Antwort in deinem Ticket {ref}",
        "notif_ticket_req_reply": "{actor} hat in {ref} geantwortet",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS.get(lang) or STRINGS[DEFAULT_LANG]
    template = table.get(key) or STRINGS[DEFAULT_LANG][key]
    return template.format(**kwargs) if kwargs else template
