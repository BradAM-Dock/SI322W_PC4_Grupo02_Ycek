"""Modelo de datos del SICOB (D-01..D-16 de la ERS, entidades DAT-__)."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# ---------------------------------------------------------------- roles (RNF-S-01)
ROLES = {
    "OPERARIO": "Operario / Asistente de Producción",
    "JEFATURA_PLANTA": "Responsable de turno / Jefatura de Planta",
    "JEFE_PLANTA": "Jefe de Planta (calibración y conformidad)",
    "ALMACEN": "Jefe de Almacén / Asistente de Almacén (APT y MP)",
    "ALMACEN_PELETIZADO": "Asistente de Almacén de Peletizado",
    "VENDEDOR": "Vendedor",
    "COSTOS": "Analista de Costos",
    "CONTADOR": "Contador",
    "COMPRAS": "Compras e Importaciones",
    "GERENTE": "Gerente (dueño)",
    "ADMIN": "Administrador del sistema",
}

# ---------------------------------------------------------------- estados (EST-__)
HOJA_ESTADOS = ["BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA",
                "COMPLETO_FIRMADO", "CONSOLIDADO", "ANULADO"]
HOJA_EDITABLE = {"BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA"}


class Usuario(Base):
    __tablename__ = "usuario"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    # RES-03 / RNF-S-03: solo un alias de rol, nunca nombre real ni datos personales.
    alias: Mapped[str] = mapped_column(String(60))
    rol: Mapped[str] = mapped_column(String(30))
    password_hash: Mapped[str] = mapped_column(String(200))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    # RF-28: designación de suplente para ingresos de MP (la decide la Gerencia, DEC-07)
    suplente_mp: Mapped[bool] = mapped_column(Boolean, default=False)
    suplente_desde: Mapped[date | None] = mapped_column(Date, nullable=True)
    suplente_hasta: Mapped[date | None] = mapped_column(Date, nullable=True)


class Sesion(Base):
    __tablename__ = "sesion"
    token: Mapped[str] = mapped_column(String(80), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)
    expira_en: Mapped[datetime] = mapped_column(DateTime)
    usuario: Mapped[Usuario] = relationship()


class Parametro(Base):
    __tablename__ = "parametro"
    clave: Mapped[str] = mapped_column(String(40), primary_key=True)
    valor: Mapped[str] = mapped_column(String(80))
    actualizado_por: Mapped[str | None] = mapped_column(String(40), nullable=True)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Articulo(Base):
    """Catálogo de artículos (MP, pigmento, peletizado, PT, scrap interno)."""
    __tablename__ = "articulo"
    codigo: Mapped[str] = mapped_column(String(20), primary_key=True)
    descripcion: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(20))  # MP, PIGMENTO, PELETIZADO, PT, SCRAP
    cuenta: Mapped[str] = mapped_column(String(10))  # cuenta de existencias (ilustrativa, Q-25)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)


class Maquina(Base):
    __tablename__ = "maquina"
    codigo: Mapped[str] = mapped_column(String(20), primary_key=True)
    descripcion: Mapped[str] = mapped_column(String(120))
    etapa: Mapped[str] = mapped_column(String(20))  # PELETIZADO | BOBINAS


# ---------------------------------------------------------------- ventas y órdenes
class Pedido(Base):  # D-01
    __tablename__ = "pedido"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    cliente: Mapped[str] = mapped_column(String(80))
    vendedor_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    producto: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    medida: Mapped[str] = mapped_column(String(30))
    espesor: Mapped[str] = mapped_column(String(30))
    color: Mapped[str] = mapped_column(String(30))
    cantidad_kg: Mapped[float] = mapped_column(Float)
    fecha_solicitada: Mapped[date] = mapped_column(Date)
    fecha_comprometida: Mapped[date] = mapped_column(Date)
    fecha_entrega_real: Mapped[date | None] = mapped_column(Date, nullable=True)
    estado: Mapped[str] = mapped_column(String(30), default="REGISTRADO")
    creado_en: Mapped[datetime] = mapped_column(DateTime)
    vendedor: Mapped[Usuario] = relationship()


class OrdenTrabajo(Base):  # D-02
    __tablename__ = "orden_trabajo"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    tipo: Mapped[str] = mapped_column(String(10))  # PEDIDO | STOCK
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("pedido.id"), nullable=True)
    decision_gerencia: Mapped[str | None] = mapped_column(String(200), nullable=True)
    producto: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    medida: Mapped[str] = mapped_column(String(30))
    color: Mapped[str] = mapped_column(String(30))
    cantidad_kg: Mapped[float] = mapped_column(Float)
    resina_virgen: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[str] = mapped_column(String(20), default="ABIERTA")
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)
    pedido: Mapped[Pedido | None] = relationship()


# ---------------------------------------------------------------- hoja de producción
class HojaProduccion(Base):  # D-03
    __tablename__ = "hoja"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[date] = mapped_column(Date)
    turno: Mapped[str | None] = mapped_column(String(10), nullable=True)
    maquina: Mapped[str | None] = mapped_column(ForeignKey("maquina.codigo"), nullable=True)
    etapa: Mapped[str | None] = mapped_column(String(20), nullable=True)
    orden_id: Mapped[int | None] = mapped_column(ForeignKey("orden_trabajo.id"), nullable=True)
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), nullable=True)
    operario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    lote: Mapped[str] = mapped_column(String(30))
    saldo_inicial_kg: Mapped[float] = mapped_column(Float, default=0.0)
    estado: Mapped[str] = mapped_column(String(20), default="BORRADOR")
    faltantes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cuadre_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    diferencia_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    tolerancia_aplicada: Mapped[float | None] = mapped_column(Float, nullable=True)
    cierre_turno: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    firmado_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), nullable=True)
    firmado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    plazo: Mapped[str | None] = mapped_column(String(20), nullable=True)  # A_TIEMPO | FUERA_DE_PLAZO
    motivo_anulacion: Mapped[str | None] = mapped_column(String(200), nullable=True)
    consolidado_id: Mapped[int | None] = mapped_column(ForeignKey("consolidado.id"), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime)

    consumos: Mapped[list["Consumo"]] = relationship(back_populates="hoja", cascade="all, delete-orphan")
    producciones: Mapped[list["Produccion"]] = relationship(back_populates="hoja", cascade="all, delete-orphan")
    orden: Mapped[OrdenTrabajo | None] = relationship()
    responsable: Mapped[Usuario | None] = relationship(foreign_keys=[responsable_id])
    operario: Mapped[Usuario] = relationship(foreign_keys=[operario_id])
    firmante: Mapped[Usuario | None] = relationship(foreign_keys=[firmado_por])


class Consumo(Base):  # RF-01
    __tablename__ = "consumo"
    id: Mapped[int] = mapped_column(primary_key=True)
    hoja_id: Mapped[int] = mapped_column(ForeignKey("hoja.id"))
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    kilos: Mapped[float] = mapped_column(Float)
    lote_mp: Mapped[str | None] = mapped_column(String(30), nullable=True)
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)
    hoja: Mapped[HojaProduccion] = relationship(back_populates="consumos")


class Produccion(Base):  # RF-02
    __tablename__ = "produccion"
    id: Mapped[int] = mapped_column(primary_key=True)
    hoja_id: Mapped[int] = mapped_column(ForeignKey("hoja.id"))
    producto: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    pt_kg: Mapped[float] = mapped_column(Float)
    merma_kg: Mapped[float] = mapped_column(Float, default=0.0)
    motivo_merma: Mapped[str | None] = mapped_column(String(120), nullable=True)
    desperdicio_kg: Mapped[float] = mapped_column(Float, default=0.0)
    evaporacion_kg: Mapped[float] = mapped_column(Float, default=0.0)
    saldo_maquina_kg: Mapped[float] = mapped_column(Float, default=0.0)
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)
    hoja: Mapped[HojaProduccion] = relationship(back_populates="producciones")


# ---------------------------------------------------------------- inventarios
class MovimientoKardex(Base):  # D-06 Kardex (APT, MP, PELETIZADO)
    __tablename__ = "kardex"
    id: Mapped[int] = mapped_column(primary_key=True)
    almacen: Mapped[str] = mapped_column(String(15))  # APT | MP | PELETIZADO
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    tipo: Mapped[str] = mapped_column(String(10))  # INGRESO | SALIDA
    kilos: Mapped[float] = mapped_column(Float)
    lote: Mapped[str | None] = mapped_column(String(30), nullable=True)
    cuenta: Mapped[str] = mapped_column(String(10))
    referencia: Mapped[str] = mapped_column(String(80))
    motivo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class RecepcionAPT(Base):  # RF-07 / RF-08
    __tablename__ = "recepcion_apt"
    id: Mapped[int] = mapped_column(primary_key=True)
    hoja_id: Mapped[int] = mapped_column(ForeignKey("hoja.id"))
    lote: Mapped[str] = mapped_column(String(30))
    producto: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    kilos_recibidos: Mapped[float] = mapped_column(Float)
    kilos_verificados: Mapped[float | None] = mapped_column(Float, nullable=True)
    diferencia_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    estado: Mapped[str] = mapped_column(String(30))  # RECIBIDO_PENDIENTE_DE_PARTE | RECIBIDO | DISPONIBLE
    recibido_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    recibido_en: Mapped[datetime] = mapped_column(DateTime)
    confirmado_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), nullable=True)
    confirmado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    hoja: Mapped[HojaProduccion] = relationship()


class PedidoMP(Base):  # D-10 pedido de materia prima
    __tablename__ = "pedido_mp"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    proveedor: Mapped[str] = mapped_column(String(80))
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    cantidad_kg: Mapped[float] = mapped_column(Float)
    origen: Mapped[str] = mapped_column(String(15))  # NACIONAL | IMPORTADO
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class MovimientoMP(Base):  # RF-09 / RF-28
    __tablename__ = "movimiento_mp"
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10))  # INGRESO | SALIDA
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    pedido_mp_id: Mapped[int | None] = mapped_column(ForeignKey("pedido_mp.id"), nullable=True)
    guia: Mapped[str | None] = mapped_column(String(30), nullable=True)
    parte: Mapped[str | None] = mapped_column(String(30), nullable=True)
    peso_kg: Mapped[float] = mapped_column(Float)
    lote: Mapped[str] = mapped_column(String(30))
    motivo: Mapped[str] = mapped_column(String(120))
    fecha_recepcion: Mapped[date | None] = mapped_column(Date, nullable=True)
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)
    por_suplente: Mapped[bool] = mapped_column(Boolean, default=False)
    orden_id: Mapped[int | None] = mapped_column(ForeignKey("orden_trabajo.id"), nullable=True)


class LoteMP(Base):  # D-09 lote de materia prima (incluye lote importado RF-27)
    __tablename__ = "lote_mp"
    codigo: Mapped[str] = mapped_column(String(30), primary_key=True)
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    pedido_mp_id: Mapped[int | None] = mapped_column(ForeignKey("pedido_mp.id"), nullable=True)
    importado: Mapped[bool] = mapped_column(Boolean, default=False)
    cubiculo: Mapped[str | None] = mapped_column(String(20), nullable=True)
    bruto_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    impurezas_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    neto_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    esperado_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    diferencia_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="LOTE_RECIBIDO")
    decision_compras: Mapped[str | None] = mapped_column(String(30), nullable=True)
    nota_compras: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cerrado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # RF-10
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class ConteoFisico(Base):  # RF-11
    __tablename__ = "conteo"
    id: Mapped[int] = mapped_column(primary_key=True)
    almacen: Mapped[str] = mapped_column(String(15))
    articulo: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    conteo_kg: Mapped[float] = mapped_column(Float)
    saldo_kardex_kg: Mapped[float] = mapped_column(Float)
    diferencia_kg: Mapped[float] = mapped_column(Float)
    responsable_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime)


# ---------------------------------------------------------------- calidad
class Calibracion(Base):  # RF-16
    __tablename__ = "calibracion"
    id: Mapped[int] = mapped_column(primary_key=True)
    orden_id: Mapped[int] = mapped_column(ForeignKey("orden_trabajo.id"))
    maquina: Mapped[str] = mapped_column(ForeignKey("maquina.codigo"))
    lote: Mapped[str] = mapped_column(String(30))
    medida_anterior: Mapped[str | None] = mapped_column(String(30), nullable=True)
    medida_calibrada: Mapped[str] = mapped_column(String(30))
    kilos_prueba: Mapped[float] = mapped_column(Float)
    resultado: Mapped[str] = mapped_column(String(15))  # CONFORME | NO_CONFORME
    vb_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    vb_en: Mapped[datetime] = mapped_column(DateTime)
    reingresada: Mapped[bool] = mapped_column(Boolean, default=False)


class NoConforme(Base):  # RF-17
    __tablename__ = "no_conforme"
    id: Mapped[int] = mapped_column(primary_key=True)
    lote: Mapped[str] = mapped_column(String(30))
    orden_id: Mapped[int | None] = mapped_column(ForeignKey("orden_trabajo.id"), nullable=True)
    producto: Mapped[str] = mapped_column(ForeignKey("articulo.codigo"))
    kilos: Mapped[float] = mapped_column(Float)
    motivo: Mapped[str] = mapped_column(String(200))
    en_apt: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[str] = mapped_column(String(15), default="NO_CONFORME")  # NO_CONFORME | REINGRESADO
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)


class Reingreso(Base):  # RF-26
    __tablename__ = "reingreso"
    id: Mapped[int] = mapped_column(primary_key=True)
    origen: Mapped[str] = mapped_column(String(15))  # CALIBRACION | NO_CONFORME
    origen_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orden_id: Mapped[int] = mapped_column(ForeignKey("orden_trabajo.id"))
    lote_origen: Mapped[str] = mapped_column(String(30))
    kilos: Mapped[float] = mapped_column(Float)
    movimiento_mp_id: Mapped[int] = mapped_column(ForeignKey("movimiento_mp.id"))
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)


# ---------------------------------------------------------------- despacho
class Despacho(Base):  # RF-22
    __tablename__ = "despacho"
    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedido.id"))
    guia: Mapped[str] = mapped_column(String(30))
    parte_salida: Mapped[str] = mapped_column(String(30))
    kilos: Mapped[float] = mapped_column(Float)
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime)


# ---------------------------------------------------------------- costos y avisos
class Consolidado(Base):  # RF-12 / RF-13
    __tablename__ = "consolidado"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date] = mapped_column(Date)
    total_hojas: Mapped[int] = mapped_column(Integer)
    total_pt_kg: Mapped[float] = mapped_column(Float)
    confirmado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    confirmado_en: Mapped[datetime] = mapped_column(DateTime)


class Aviso(Base):  # RF-06
    __tablename__ = "aviso"
    id: Mapped[int] = mapped_column(primary_key=True)
    destinatario_rol: Mapped[str] = mapped_column(String(30))
    hoja_id: Mapped[int | None] = mapped_column(ForeignKey("hoja.id"), nullable=True)
    tipo: Mapped[str] = mapped_column(String(30))
    mensaje: Mapped[str] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime)
    leido: Mapped[bool] = mapped_column(Boolean, default=False)


class Auditoria(Base):  # RNF-S-02
    __tablename__ = "auditoria"
    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime)
    usuario: Mapped[str] = mapped_column(String(40))
    rol: Mapped[str] = mapped_column(String(30))
    accion: Mapped[str] = mapped_column(String(40))
    entidad: Mapped[str] = mapped_column(String(30))
    entidad_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    resultado: Mapped[str] = mapped_column(String(10))  # OK | DENEGADO
    valor_anterior: Mapped[str | None] = mapped_column(Text, nullable=True)
    valor_nuevo: Mapped[str | None] = mapped_column(Text, nullable=True)
    detalle: Mapped[str | None] = mapped_column(Text, nullable=True)
