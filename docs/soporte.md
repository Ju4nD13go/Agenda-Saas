# Soporte: alguien no puede entrar a su cuenta

Quien olvida su contraseña sin haber confirmado su correo no recibe un enlace para crear otra. Recibe un botón para escribir al WhatsApp de soporte (`SUPPORT_WHATSAPP`). Ese mismo botón también le llega a quien controle un correo mal escrito (por ejemplo `gmial.com`). Por eso, en el chat puedes estar hablando con un desconocido que quiere quedarse con la cuenta.

## Regla de oro

Saber el correo, el nombre o lo que sale en la página pública del negocio no prueba nada. Eso lo sabe cualquiera que haya recibido el correo o visto la página.

## Pasos

1. **Comprueba quién es por otro canal.**
   - **Si es el dueño:** llámalo al teléfono que ya tenías antes de este chat. Sirve el del negocio guardado en el admin o el de cuando lo sumaste a la beta. Nunca llames al número que te escriben ni a uno que te den en el chat.
   - **Si es un profesional:** pídele a su dueño que te confirme que es de su equipo.
   - **Si no puedes comprobarlo así:** no cambies nada. Explícale con calma que por seguridad no se puede.
2. **Si el correo está mal escrito, corrígelo en el admin** (Usuarios → la cuenta → Correo electrónico). Al cambiarlo, la cuenta queda con el correo sin confirmar. Después la persona lo confirma desde el aviso amarillo del panel.
3. **Pon una contraseña temporal** en el admin («Cambiar contraseña» en la cuenta). Díctasela en la llamada, nunca por el chat.
4. **Si hubo muchos intentos fallidos**, desbloquéala con `uv run python manage.py unlock_login correo@ejemplo.com`.
5. **Pídele que confirme su correo apenas entre.** Desde ese momento, si vuelve a olvidar la contraseña, la recupera sola con «¿Olvidaste tu contraseña?».
6. **Anota el caso:** quién pidió ayuda, cuándo, cómo comprobaste quién era y qué cambiaste.

## Datos personales

El chat de WhatsApp guarda el correo y lo que hablen. No pidas documentos ni datos que no necesites. Borra el chat cuando cierres el caso. El aviso de privacidad (semana 6) debe mencionar este canal.
