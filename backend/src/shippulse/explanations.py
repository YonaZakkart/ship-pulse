"""Plain-language advice from fixed rules, never generated from remote page content."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class PlainAdvice(BaseModel):
    model_config = ConfigDict(frozen=True)
    title: str
    meaning: str
    action: str
    check: str


class PlainSummary(BaseModel):
    model_config = ConfigDict(frozen=True)
    checked: str
    assessment: str
    caveat: str


# Each entry is (English, Spanish), each with title, meaning, action, verification.
ADVICE = {
    "availability": (
        (
            "Some visits failed",
            "Some checks could not get a successful response. People may see an error or "
            "be unable to open this address.",
            "Check your hosting and application logs at the time of the failures. Fix the"
            " reported errors before adjusting speed or cache settings.",
            "Open the affected address, then repeat this small check after five minutes. "
            "Confirm the failed responses have stopped.",
        ),
        (
            "Algunas visitas fallaron",
            "Algunas comprobaciones no recibieron una respuesta correcta. Una persona "
            "podría ver un error o no poder abrir esta dirección.",
            "Revisa los registros del alojamiento y de la aplicación a la hora de los "
            "fallos. Resuelve esos errores antes de ajustar la velocidad o la caché.",
            "Abre la dirección afectada y repite esta revisión después de cinco minutos. "
            "Comprueba que las respuestas fallidas hayan desaparecido.",
        ),
    ),
    "latency": (
        (
            "Some responses were slow",
            "Some checks took longer to get a response. This can make the app feel slow, "
            "but this check does not identify the cause.",
            "Compare timings with your hosting logs. Review slow application work, "
            "database calls and external services before choosing a fix.",
            "Repeat the same check after a change and the five-minute cooldown. Compare "
            "similar conditions; one faster result does not prove the cause is fixed.",
        ),
        (
            "Algunas respuestas tardaron",
            "Algunas comprobaciones tardaron más en recibir respuesta. La aplicación "
            "podría sentirse lenta, pero esta revisión no identifica la causa.",
            "Compara los tiempos con los registros de tu alojamiento. Revisa el trabajo "
            "de la aplicación, las consultas a datos y los servicios externos antes de "
            "elegir un cambio.",
            "Repite la revisión tras el cambio y la espera de cinco minutos. Compara "
            "condiciones parecidas; un resultado más rápido no demuestra por sí solo que "
            "se resolvió la causa.",
        ),
    ),
    "tls_invalid": (
        (
            "The secure connection could not be verified",
            "The available evidence did not establish a valid encrypted connection. "
            "Visitors may receive a browser warning.",
            "Check the domain and certificate in your hosting settings. Keep certificate "
            "verification enabled.",
            "Open the exact HTTPS address and check the browser's certificate "
            "information. Repeat the check once the certificate problem is resolved.",
        ),
        (
            "No se pudo verificar la conexión segura",
            "La evidencia disponible no confirma una conexión cifrada válida. El "
            "navegador de una persona podría mostrar una advertencia.",
            "Revisa el dominio y el certificado en la configuración del alojamiento. "
            "Mantén activada la verificación del certificado.",
            "Abre la dirección HTTPS exacta y consulta los datos del certificado en el "
            "navegador. Repite la revisión cuando se haya resuelto el problema.",
        ),
    ),
    "tls_expiry": (
        (
            "Check the certificate renewal",
            "The observed certificate is expired or close to expiring. An expired "
            "certificate can prevent visitors from opening the app safely.",
            "Check automatic renewal with your hosting provider. Renew an expired "
            "certificate before making less urgent configuration changes.",
            "Check the new expiration date in the browser and run another check after the"
            " cooldown.",
        ),
        (
            "Revisa la renovación del certificado",
            "El certificado observado ya caducó o está cerca de caducar. Si caduca, puede"
            " impedir que las personas abran la aplicación de forma segura.",
            "Comprueba la renovación automática con tu proveedor de alojamiento. Renueva "
            "un certificado caducado antes de hacer cambios de menor urgencia.",
            "Consulta la nueva fecha de caducidad en el navegador y vuelve a revisar "
            "después de la pausa por dominio.",
        ),
    ),
    "tls_metadata": (
        (
            "Some certificate information is missing",
            "We could not read all certificate details. Missing information does not "
            "prove the connection is unsafe.",
            "Check the certificate and its expiration date in your browser or hosting "
            "panel before deciding whether anything needs changing.",
            "Confirm the domain matches and note the expiration date. A later check may "
            "collect the missing information.",
        ),
        (
            "Faltan algunos datos del certificado",
            "No pudimos leer todos los datos del certificado. Que falte información no "
            "demuestra que la conexión sea insegura.",
            "Consulta el certificado y su fecha de caducidad en el navegador o en tu "
            "alojamiento antes de decidir si hace falta cambiar algo.",
            "Comprueba que corresponde al dominio y anota su fecha de caducidad. Una "
            "revisión posterior puede completar los datos que faltan.",
        ),
    ),
    "hsts": (
        (
            "Tell browsers to keep using HTTPS",
            "This response did not tell browsers to use encrypted connections on future "
            "visits. This does not mean the current connection was unencrypted.",
            "After confirming HTTPS works on your domain, enable the HSTS setting in your"
            " hosting or server configuration.",
            "Check that HTTPS responses include Strict-Transport-Security with a positive"
            " max-age. This review checks only the submitted address.",
        ),
        (
            "Indica al navegador que siga usando HTTPS",
            "Esta respuesta no indicó al navegador que use conexiones cifradas en visitas"
            " futuras. Eso no significa que la conexión actual haya ido sin cifrar.",
            "Después de comprobar que HTTPS funciona en tu dominio, activa la opción HSTS"
            " en tu alojamiento o servidor.",
            "Comprueba que las respuestas HTTPS incluyen Strict-Transport-Security con "
            "max-age mayor que cero. Esta revisión solo comprueba la dirección enviada.",
        ),
    ),
    "nosniff": (
        (
            "Make file types explicit to the browser",
            "This response lacked an instruction that stops the browser from guessing a "
            "file's type. Adding it strengthens how files are handled.",
            "Enable X-Content-Type-Options: nosniff in your hosting or server, and make "
            "sure files declare their correct type.",
            "Check the response headers and open the app to confirm scripts, styles and "
            "downloads still work.",
        ),
        (
            "Aclara al navegador qué tipo de archivo recibe",
            "A esta respuesta le faltó una indicación para que el navegador no adivine el"
            " tipo de archivo. Añadirla refuerza cómo se tratan los archivos.",
            "Activa X-Content-Type-Options: nosniff en tu alojamiento o servidor y "
            "asegúrate de que cada archivo declare su tipo correcto.",
            "Revisa las cabeceras de respuesta y abre la aplicación para comprobar que "
            "sus scripts, estilos y descargas siguen funcionando.",
        ),
    ),
    "csp": (
        (
            "Review which content the page may load",
            "This HTML response did not declare an enforced list of allowed content "
            "sources. This is a missing protection signal, not proof of an attack.",
            "List the scripts, styles and services the page needs. Test a content policy "
            "in report-only mode, then enforce a policy that fits the app.",
            "Check the app's main flows and the browser reports. Report-only mode "
            "observes problems; it does not block content. Confirm the final response has"
            " Content-Security-Policy.",
        ),
        (
            "Revisa qué contenido puede cargar la página",
            "Esta respuesta HTML no declaró una lista de orígenes de contenido permitidos"
            " que el navegador aplique. Es una señal de protección ausente, no una prueba"
            " de ataque.",
            "Identifica los scripts, estilos y servicios que necesita la página. Prueba "
            "una política de contenido en modo de informes y después aplica una que se "
            "ajuste a tu aplicación.",
            "Prueba los flujos principales y consulta los informes del navegador. El modo"
            " de informes observa problemas, pero no bloquea contenido. Confirma que la "
            "respuesta final tenga Content-Security-Policy.",
        ),
    ),
    "cache": (
        (
            "Decide what browsers may save",
            "This response did not declare a storage policy. We cannot tell whether "
            "saving this content would be appropriate or make it faster.",
            "Start with a private policy that asks the browser to recheck the page. Use "
            "no-store for sensitive responses. Long-lived public caching belongs only on "
            "versioned public files.",
            "Check Cache-Control on each type of response. Confirm private information is"
            " never stored in a shared cache and users see updated content.",
        ),
        (
            "Decide qué puede guardar el navegador",
            "Esta respuesta no declaró una política de almacenamiento. No podemos saber "
            "si guardar este contenido sería adecuado o lo haría más rápido.",
            "Empieza con una política privada que obligue al navegador a comprobar de "
            "nuevo la página. Usa no-store para respuestas sensibles. La caché pública de"
            " larga duración corresponde solo a archivos públicos versionados.",
            "Revisa Cache-Control en cada tipo de respuesta. Comprueba que los datos "
            "privados nunca se guarden en una caché compartida y que se vea el contenido "
            "actualizado.",
        ),
    ),
    "coverage": (
        (
            "The check could not collect every sample",
            "The small time or request budget ended before all planned checks finished. "
            "The result has more uncertainty.",
            "Repeat at another time after the five-minute cooldown. Keep the same gentle limits.",
            "Check whether the next report collects the full sample. If it remains "
            "incomplete, review connection times and redirects.",
        ),
        (
            "La revisión no reunió todas las muestras",
            "Se agotó el pequeño presupuesto de tiempo o peticiones antes de terminar las"
            " comprobaciones previstas. El resultado tiene más incertidumbre.",
            "Repite en otro momento después de la espera de cinco minutos. Mantén los "
            "mismos límites suaves.",
            "Comprueba si el siguiente informe completa la muestra. Si sigue incompleta, "
            "revisa los tiempos de conexión y las redirecciones.",
        ),
    ),
    "baseline": (
        (
            "Keep these response times as a reference",
            "These timings describe this small check, not what every visitor will experience.",
            "Save the timings outside ShipPulse if you want to compare future changes; "
            "reports here are temporary.",
            "Compare the same address under similar conditions and at more than one time of day.",
        ),
        (
            "Guarda estos tiempos como referencia",
            "Estos tiempos describen esta pequeña revisión, no lo que experimentará cada "
            "visitante.",
            "Guarda los tiempos fuera de ShipPulse si quieres comparar cambios futuros; "
            "los informes aquí son temporales.",
            "Compara la misma dirección en condiciones parecidas y en más de un momento del día.",
        ),
    ),
    "cache_maintenance": (
        (
            "Keep private content private",
            "A storage policy was present. Its presence alone does not prove it is "
            "correct for every page or user.",
            "Review which responses contain personal information. Keep them out of shared"
            " caches and use no-store for sensitive content.",
            "Check the policy on public files and personalized pages separately.",
        ),
        (
            "Mantén privado el contenido personal",
            "Había una política de almacenamiento. Su presencia por sí sola no demuestra "
            "que sea correcta para todas las páginas o personas.",
            "Revisa qué respuestas contienen información personal. Evita guardarlas en "
            "cachés compartidas y usa no-store para contenido sensible.",
            "Comprueba por separado la política de los archivos públicos y la de las "
            "páginas personalizadas.",
        ),
    ),
    "repeat": (
        (
            "Check again at another time",
            "This is a snapshot of one address. Traffic, hosting wake-up time and "
            "external services can change the result.",
            "Repeat the same gentle check at another time, respecting the five-minute cooldown.",
            "Look for repeated patterns before attributing a change to a particular fix.",
        ),
        (
            "Vuelve a revisar en otro momento",
            "Esta es una observación puntual de una dirección. El tráfico, el arranque "
            "del alojamiento y los servicios externos pueden cambiar el resultado.",
            "Repite la misma revisión suave en otro momento, respetando la espera de "
            "cinco minutos.",
            "Busca patrones repetidos antes de atribuir un cambio a una corrección concreta.",
        ),
    ),
}


def plain_advice(code: str, locale: Literal["en", "es"]) -> PlainAdvice:
    title, meaning, action, check = ADVICE[code][locale == "es"]
    return PlainAdvice(title=title, meaning=meaning, action=action, check=check)
