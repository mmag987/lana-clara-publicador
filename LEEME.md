# Publicador automático de Lana Clara

Publica solos tus reels en Instagram con la **API oficial de Instagram**, gratis.

**Cómo funciona:**

1. Haces el reel con tu plantilla (`npm run reel`).
2. Corres `programar.py`: copia el video, lo anota en `calendario.json` con su fecha y descripción, y lo sube a GitHub.
3. GitHub revisa el calendario cada 15 minutos. Cuando llega la hora, le pasa el video a Instagram y lo publica.
4. Lo publicado queda anotado en `publicados.json`, con el enlace al reel, para que nunca se repita.

Ya no eliges archivos en ninguna ventana y tu Mac puede estar apagada.

Los 10 reels del 4 al 13 de diciembre siguen en Meta Business Suite. El calendario automático empieza el **14 de diciembre** para no encimarse.

---

## Configuración (una sola vez, unos 20 minutos)

### Paso 1. Bajar el publicador a tu Mac

Descomprime `lana-clara-publicador.zip` en tu Escritorio. Debe quedar la carpeta `~/Desktop/lana-clara-publicador`.

### Paso 2. Crear tu repositorio en GitHub

Abre la Terminal y corre:

```bash
cd ~/Desktop/lana-clara-publicador
bash instalar.sh
```

El script:
- instala `gh`, la herramienta de GitHub (con Homebrew, que ya tienes);
- te pide iniciar sesión en GitHub en tu navegador;
- crea el repositorio **público** `lana-clara-publicador` y sube todo;
- activa **GitHub Pages**, que da a cada video una dirección pública. Instagram necesita esa dirección para descargar el video.

> ¿Por qué público? GitHub Pages es gratis solo en repositorios públicos, y las corridas automáticas son ilimitadas en ellos. Lo único que se ve es el código, los videos y las descripciones. Tus claves van como **secretos** y nadie puede verlas, ni siquiera tú después de guardarlas. Ten en cuenta que alguien que revise tu repositorio podría ver un reel antes de que salga.

### Paso 3. Crear la app de Meta y sacar el token de Instagram

Meta va cambiando los nombres de los botones. Si alguno no coincide exactamente, busca el más parecido.

1. Entra a **https://developers.facebook.com** e inicia sesión con tu Facebook.
   Si es tu primera vez, te pedirá registrarte como desarrollador (confirmas tu correo o teléfono). Es gratis.
2. Ve a **Mis apps → Crear app**.
   - Nombre: `Lana Clara Publicador`.
   - Caso de uso: **"Administrar mensajes y contenido en Instagram"** (Instagram API).
   - Si te pregunta por un portafolio comercial, puedes decir que no por ahora.
   - Termina con **Crear app**.
3. En el panel de la app, abre **Casos de uso → Instagram → Personalizar** (o "Configuración de la API con inicio de sesión de Instagram").
   Revisa que estén los permisos **instagram_business_basic** e **instagram_business_content_publish**. Si alguno falta, dale **Agregar**.
4. Agrega tu cuenta como evaluadora:
   - En la app: **Roles de la app → Roles → Agregar personas → Evaluador de Instagram**, y escribe `lanaclara.mx`.
   - En Instagram, acepta la invitación. Desde la compu entra a **https://www.instagram.com/accounts/manage_access/** con @lanaclara.mx, abre la pestaña **Invitaciones de evaluador** y dale **Aceptar**.
5. Regresa a **Configuración de la API con inicio de sesión de Instagram**. En **"Generar tokens de acceso"**, dale **Agregar cuenta**, entra con @lanaclara.mx y acepta los permisos. Luego da **Generar token** junto a tu cuenta.
6. Copia el token: es un texto largo que empieza con `IG`. **No lo pegues en ningún chat ni archivo.** Lo vas a pegar en el paso 5, directo en GitHub.

La app se queda en **modo desarrollo**, y así está bien: no necesitas que Meta la revise porque solo la usa tu propia cuenta.

### Paso 4. Crear el token de GitHub para renovar el de Instagram

El token de Instagram vence a los 60 días. Cada lunes, GitHub lo renueva solo y guarda el nuevo, pero para guardarlo necesita un permiso:

1. Entra a **https://github.com/settings/personal-access-tokens/new**.
2. Llena así:
   - **Token name:** `renovar token instagram`
   - **Expiration:** la más larga que te deje (1 año). Pon un recordatorio en tu calendario para hacer uno nuevo.
   - **Repository access:** *Only select repositories* → `lana-clara-publicador`
   - **Permissions → Repository permissions → Secrets:** *Read and write*
3. Dale **Generate token** y cópialo. También empieza con `github_pat_`, y tampoco va en ningún chat.

### Paso 5. Guardar los dos tokens como secretos y probar

```bash
cd ~/Desktop/lana-clara-publicador
bash secretos.sh
```

Te pide pegar el token de Instagram y luego el de GitHub. No se ve nada mientras pegas, es normal. Al final hace una **corrida de prueba que no publica nada**: revisa que el token funcione y que los videos estén en línea.

Si sale `✅ Todo bien`, ya quedó.

---

## Uso diario

1. Haz tu reel como siempre:
   ```bash
   cd ~/Desktop/reels && npm run reel
   ```
2. Prográmalo:
   ```bash
   python3 ~/Desktop/lana-clara-publicador/programar.py ~/Desktop/reels/salida/NOMBRE-DEL-REEL.mp4 --guion ~/Desktop/reels/guion.json
   ```

Para que tome la descripción y la fecha solas, agrega dos campos a tu `guion.json`:

```json
{
  "titulo": "Tu café de $45 cuesta $16,425",
  "descripcion": "Ese cafecito de $45 al día te cuesta $16,425 al año ☕\n\n#gastohormiga #ahorro #lanaclara",
  "publicar": "2026-12-14 19:30",
  ...
}
```

- `publicar` es opcional. Si no lo pones, el reel va al **siguiente día libre a las 7:30 pm** (hora del centro de México).
- La descripción también se puede dar en el comando: `--descripcion "texto"` o `--descripcion-archivo descripcion.txt`.
- Para cambiar la hora por defecto: `--hora 13:00`.

Cuando dice `☁️ Subido`, ya terminaste.

**Atajo opcional.** Corre esto una vez y después basta con escribir `programar salida/NOMBRE.mp4 --guion guion.json` dentro de `~/Desktop/reels`:

```bash
echo 'alias programar="python3 ~/Desktop/lana-clara-publicador/programar.py"' >> ~/.zshrc && source ~/.zshrc
```

### Ver qué está programado

```bash
python3 ~/Desktop/lana-clara-publicador/publicar.py --revisar
```

O abre `calendario.json` en GitHub. Para mover o quitar un reel que todavía no sale, edita `calendario.json`, guarda y súbelo:

```bash
cd ~/Desktop/lana-clara-publicador && git pull && git commit -am "Cambiar calendario" && git push
```

### Saber si se publicó

- En `publicados.json` de tu repositorio aparece cada reel con su enlace y la hora en que salió.
- En la pestaña **Actions** de tu repositorio, cada corrida en verde salió bien.
- Si algo falla, **GitHub te manda un correo**.

---

## Cosas que conviene saber

- **Hora real de publicación.** GitHub revisa cada 15 minutos y a veces arranca unos minutos tarde. Un reel de las 7:30 pm sale más o menos entre 7:30 y 7:50.
- **Si falla.** Si Instagram rechaza un reel, se reintenta en la siguiente revisión, hasta 3 veces. Después se marca como fallido en `publicados.json` con el motivo, para no llenarte de correos. Para reintentarlo, borra su entrada de `publicados.json`.
- **Si se atrasa más de 24 horas** (por ejemplo, porque venció el token), el reel ya no sale solo para que no aparezca a deshoras. Ponle una fecha nueva en el calendario.
- **Límite de Instagram:** 50 publicaciones por API cada 24 horas, más que suficiente.
- **Videos que acepta Instagram:** MP4 H.264 con audio AAC, de 3 segundos a 15 minutos, máximo 300 MB, vertical 9:16. Tu plantilla ya los saca así.
- **Espacio:** GitHub Pages permite 1 GB, unos 200 reels de los tuyos. Cuando te acerques, borra de `videos/` los que ya salieron.
- **Sin actividad:** GitHub pausa las tareas automáticas de un repositorio público que pasa 60 días sin cambios. Cada reel publicado cuenta como cambio, así que mientras publiques no pasa nada.

## Problemas comunes

| Mensaje | Qué hacer |
|---|---|
| `Falta el secreto IG_TOKEN` | Corre `bash secretos.sh` |
| `El token no funciona` o `HTTP 400 (código 190)` | El token venció o se revocó. Genera otro (paso 3.5) y vuelve a correr `bash secretos.sh` |
| `el video aún no está en línea` | GitHub Pages tarda 1 o 2 minutos después de subir. Si sigue, revisa en **Settings → Pages** que esté activo con la rama `main` |
| `Instagram rechazó el video` | Revisa que el video sea vertical, MP4 y dure más de 3 segundos |
| Falla la renovación del token | Revisa que el token de GitHub del paso 4 no haya vencido y tenga *Secrets: Read and write* |

## Archivos

- `publicar.py`: el que publica. Corre en GitHub cada 15 minutos.
- `programar.py`: el que usas en tu Mac para agregar reels.
- `calendario.json`: lo programado (fecha en hora CDMX, video y descripción).
- `publicados.json`: lo que ya salió. Lo escribe GitHub; no lo edites salvo para reintentar.
- `.github/workflows/publicar.yml`: la revisión automática cada 15 minutos.
- `.github/workflows/renovar-token.yml`: renueva el token de Instagram cada lunes.
- `instalar.sh` y `secretos.sh`: configuración inicial.
- `tests/`: pruebas con un Instagram simulado (`python3 -m unittest discover tests`).
