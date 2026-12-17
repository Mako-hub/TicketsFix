# Despliegue en Oracle Cloud Always Free

Guía para dejar TicketsFix funcionando en `https://ticketsfix.makotech.ch` sin pagar hosting.
El instalador hace casi todo; tú solo creas la máquina, apuntas el DNS y ejecutas un comando.

---

## Lo que solo puedes hacer tú

1. **Crear la cuenta y la VM en Oracle** (necesita tu tarjeta de verificación).
2. **Añadir el registro DNS** en Hostinger.
3. **Ejecutar el instalador** por SSH (una sola orden).

Todo lo demás —Python, dependencias, systemd, Caddy, HTTPS, firewall y backups— lo hace `deploy/install.sh`.

---

## 1. Cuenta de Oracle

1. Entra en <https://www.oracle.com/cloud/free/> y pulsa **Start for free**.
2. Usa tu email real y verifica la cuenta.
3. **Región principal**: elige **Switzerland North (Zurich)**, **Germany Central (Frankfurt)** o **Spain (Madrid)**. Solo esa región es gratuita; no se puede cambiar después.
4. Añade la tarjeta. Hacen un cargo temporal de verificación (≈1 USD) que se devuelve. **No cobran** si te quedas en Always Free.
5. Espera la confirmación (a veces tarda unas horas).

> Si te ofrecen "upgrade" o recursos de pago durante el alta, recházalos. Always Free es suficiente.

---

## 2. Crear la máquina

En la consola de Oracle: **Compute → Instances → Create instance**.

- **Name**: `ticketsfix`
- **Image**: Canonical Ubuntu **24.04**
- **Shape**: **Ampere / VM.Standard.A1.Flex**
  - 2 OCPU y 8 GB de RAM (puedes usar 4/24, pero 2/8 sobra)
  - Si aparece *"Out of host capacity"*, prueba otro **Availability Domain** o reintenta más tarde. Como último recurso usa `VM.Standard.E2.1.Micro` (también gratis, 1 GB).
- **Networking**: deja la VCN por defecto y marca **Assign a public IPv4 address**.
- **SSH keys**: **Generate a key pair** y descarga la clave privada. Guárdala; la necesitarás para entrar.
- **Boot volume**: 50 GB es suficiente (el límite gratuito total es 200 GB).

Anota la **IP pública** de la instancia.

### Abrir los puertos en la VCN

**Networking → Virtual Cloud Networks → tu VCN → Security Lists → Default Security List → Add Ingress Rules**:

| Source CIDR | IP Protocol | Destination Port Range |
| --- | --- | --- |
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

Sin esto, el certificado HTTPS no se puede emitir. El instalador ya abre los puertos dentro de Ubuntu.

---

## 3. DNS en Hostinger

En hPanel: **Dominios → makotech.ch → DNS / Nameservers → Administrar registros DNS**.

Añade un registro **A**:

| Tipo | Nombre | Valor | TTL |
| --- | --- | --- | --- |
| A | `tickets` | IP pública de la VM | 3600 |

El sitio actual de `makotech.ch` no se toca. Espera unos minutos a que propague.

Comprueba desde tu equipo:

```bash
dig +short ticketsfix.makotech.ch
```

Debe devolver la IP de Oracle.

---

## 4. Subir el proyecto y ejecutar el instalador

La forma rápida, desde tu ordenador y en la carpeta del proyecto:

```bash
chmod 600 ~/ruta/a/tu-clave.key
./deploy/push.sh ubuntu@IP_PUBLICA ~/ruta/a/tu-clave.key
```

Eso sube el proyecto a `/opt/ticketsfix` y lanza el instalador por SSH. Te pedirá cuatro datos:

- dominio → `ticketsfix.makotech.ch`
- email para el certificado → tu correo
- email del administrador → el que usarás para entrar
- nombre del administrador

Al terminar te muestra la **contraseña generada**. Guárdala antes de cerrar la terminal.

<details>
<summary>Alternativa manual (rsync + ssh)</summary>

```bash
rsync -az --rsync-path="sudo rsync" \
  --exclude '.venv' --exclude 'data' --exclude '__pycache__' \
  --exclude '.pytest_cache' --exclude '.git' \
  ./ ubuntu@IP_PUBLICA:/opt/ticketsfix/

ssh -i ~/ruta/a/tu-clave.key ubuntu@IP_PUBLICA
sudo bash /opt/ticketsfix/deploy/install.sh
```
</details>

---

## 5. Comprobar

```bash
systemctl status ticketsfix
journalctl -u ticketsfix -f
curl -I https://ticketsfix.makotech.ch
```

Abre `https://ticketsfix.makotech.ch`, entra con el email y la contraseña del resumen y cambia la contraseña desde **Mi perfil** si quieres.

### Integración con el formulario de makotech.ch

El formulario de `https://makotech.ch` crea un ticket real en TicketsFix mediante `POST /api/intake/contact`, autenticado con una API key compartida. Si TicketsFix no responde, `api/contact.php` envía la consulta por correo como respaldo.

1. En el servidor de TicketsFix, consulta la clave generada por el instalador:

   ```bash
   sudo grep '^TF_INTAKE_API_KEY=' /etc/ticketsfix.env
   ```

   El instalador la crea en la primera instalación y la conserva al actualizar. Los tickets entran en la primera empresa activa; si tienes varias, fija `TF_INTAKE_COMPANY_ID` o `TF_INTAKE_COMPANY_SLUG` en `/etc/ticketsfix.env` y reinicia el servicio.

2. En Hostinger, edita `api/mail-config.php` del sitio `makotech.ch` y añade:

   ```php
   'ticketsfix_url'     => 'https://ticketsfix.makotech.ch',
   'ticketsfix_api_key' => 'LA_MISMA_CLAVE_DE_TF_INTAKE_API_KEY',
   'ticketsfix_timeout' => 6, // segundos (1-15)
   ```

   `api/.htaccess` bloquea el acceso web a `mail-config.php`. Si omites estas claves, el formulario sigue funcionando solo con correo.

3. Comprueba el endpoint desde el servidor de TicketsFix (sin exponer la clave en el historial):

   ```bash
   set -a; . /etc/ticketsfix.env; set +a
   curl -sS -X POST "http://127.0.0.1:8000/api/intake/contact" \
     -H "Content-Type: application/json" \
     -H "X-Intake-Key: $TF_INTAKE_API_KEY" \
     -d '{"name":"Prueba","email":"prueba@example.ch","platform":"Linux","type":"service","details":"Ticket de prueba","lang":"ES"}'
   ```

   Debe responder `201` con `ticket_ref`. Luego envía una consulta real desde `https://makotech.ch` y verifica que aparece en TicketsFix.

---

## Operación diaria

| Tarea | Comando |
| --- | --- |
| Ver estado | `sudo systemctl status ticketsfix` |
| Ver logs en vivo | `sudo journalctl -u ticketsfix -f` |
| Reiniciar | `sudo systemctl restart ticketsfix` |
| Backup manual | `sudo /usr/local/sbin/ticketsfix-backup.sh` |
| Ver backups | `sudo ls -lh /var/backups/ticketsfix` |
| Renovar HTTPS | automático (Caddy) |

Los backups corren cada día a las 03:30 y se conservan 14 días en `/var/backups/ticketsfix`.

### Actualizar el proyecto

Desde tu ordenador:

```bash
rsync -az --rsync-path="sudo rsync" \
  --exclude '.venv' --exclude 'data' --exclude '__pycache__' \
  --exclude '.pytest_cache' --exclude '.git' \
  ./ ubuntu@IP_PUBLICA:/opt/ticketsfix/
```

Y en el servidor:

```bash
sudo bash /opt/ticketsfix/deploy/install.sh
```

El instalador es idempotente: reutiliza el entorno, conserva la base de datos y no duplica el administrador.

### Restaurar un backup

```bash
sudo systemctl stop ticketsfix
cd /var/backups/ticketsfix
gunzip -c tickets-AAAAMMDD-HHMMSS.db.gz | sudo tee /var/lib/ticketsfix/tickets.db >/dev/null
sudo chown ticketsfix:ticketsfix /var/lib/ticketsfix/tickets.db
sudo systemctl start ticketsfix
```

---

## Problemas típicos

**"Out of host capacity" al crear la VM**
No hay núcleos ARM libres en ese dominio. Prueba otro Availability Domain, otra hora, o la forma `VM.Standard.E2.1.Micro`.

**El dominio no carga y `curl -I` falla**
Faltan los puertos 80/443 en la Security List de la VCN, o el DNS aún no apunta a la IP. Comprueba con `dig +short ticketsfix.makotech.ch`.

**Caddy no obtiene el certificado**
Suele ser DNS o puertos. Revisa `sudo journalctl -u caddy -n 50`. Cuando DNS y puertos estén bien, Caddy reintenta solo.

**502 Bad Gateway**
El servicio está caído. Mira `sudo journalctl -u ticketsfix -n 50`. Lo habitual es un fallo de permisos en `/var/lib/ticketsfix`.

**He olvidado la contraseña del admin**
En el servidor:

```bash
sudo -u ticketsfix env TF_DATA_DIR=/var/lib/ticketsfix TF_DB=/var/lib/ticketsfix/tickets.db \
  TF_ADMIN_PASSWORD="NuevaClaveLarga123" \
  /opt/ticketsfix/.venv/bin/python /opt/ticketsfix/deploy/create_admin.py \
  --email OTRO_EMAIL@makotech.ch --name "Admin"
```

Crea un administrador nuevo; después puedes desactivar el antiguo desde **Equipo**.

---

## Qué instala exactamente

- Python 3, venv y dependencias del proyecto.
- Usuario de sistema `ticketsfix` sin login.
- Servicio systemd con reinicio automático y sandbox básico.
- Caddy como proxy inverso con HTTPS automático.
- Reglas de firewall para 80/443.
- Backups diarios de SQLite y adjuntos.
- Datos persistentes en `/var/lib/ticketsfix`.

Coste mensual: **0 €** dentro de Always Free.
