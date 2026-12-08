# constitucion.md — Principios del SICOB

Reglas que gobiernan toda decisión de diseño y de código del MVP. Si una tarea contradice un principio, gana el principio y la tarea se replantea.

1. **La ERS manda.** Cada función del software nace de un RF o RNF de la ERS final y conserva su ID (RF-07 → RSW-07). No se agregan funciones sin requisito de origen; lo que falte en la ERS se registra como pregunta abierta, no se inventa.
2. **El sistema registra y avisa; las personas deciden (RNF-O-01).** El software no firma, no da conformidad, no devuelve hojas, no despacha, no ordena producir para stock ni reclama al proveedor. Solo guarda la decisión de quien tiene la autoridad.
3. **Registro en el origen.** La hoja de producción se llena durante el turno por quien opera la máquina; la corrección también ocurre en el origen, nunca en Costos.
4. **Ningún dato sin dueño.** Toda creación, modificación, firma, anulación y todo intento denegado queda auditado con usuario, fecha y hora y valor anterior (RNF-S-02).
5. **Acceso por rol, denegar por defecto (RNF-S-01).** Cada acción sensible declara su rol autorizado en el servidor; la interfaz oculta lo que el servidor denegaría, pero la seguridad no depende de la interfaz.
6. **Privacidad (RES-03, RNF-S-03).** Usuarios con alias de rol; no se guardan nombres, documentos ni remuneraciones. Los datos del repositorio son sintéticos.
7. **Números de negocio configurables.** Tolerancia de cuadre, plazo R7, horario de turnos y cuentas son parámetros (Q-24, Q-25, EE-04), con dueño definido (Costos o Gerencia) y cambio auditado.
8. **Integridad antes que comodidad (RNF-I-01).** Cantidades en kg, positivas y numéricas; códigos solo del catálogo; los mismos identificadores de lote, turno y orden en todos los registros relacionados.
9. **Verificación ejecutable.** Cada RSW tiene al menos una prueba nominal y, cuando aplica, una negativa. Un resultado solo se reporta si salió de una ejecución real (`probar.sh`).
10. **Simple y portable.** Python + SQLite + una interfaz web sin compilación: se instala en una PC de la empresa con un comando y se puede migrar a otro motor sin tocar las reglas de negocio.
