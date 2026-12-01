import pygame
import sys
import time
import numpy as np
from Rutas import BASE

rpms=(
3000,
3200,
3400,
3600,
3800,  # Tramo bajo-medio
4000,
4200,
4400,
4600,
4800,
5000,
5200,
5400,
5600,
5800,  # Tramo medio-alto
6000,
6200,
6400,
6600,
6800,
7000,
7200,
7400,
7600,
7800,  # Zona de potencia
8000,
8200,
8400,
8600,
8800
)

FUNDIDO=0.040       # s de cruce entre dos muestras
LARGO_CINTA=2.0     # s de cinta
COLA=0.3            # s escritos por delante de E por si un frame llega tarde
COLA_HUECO=1.5      # si los frames van lentos (pestaña en segundo plano) la cola cubre 1,5 veces el hueco
RAMPA_PAN=0.05      # s para llegar al volumen y paneo nuevos
WEB=sys.platform=="emscripten"
if WEB:
    MARGEN=0.005    # en web L es exacta (se cuentan los bloques del mixer)
else:
    MARGEN=0.05     # en escritorio L se estima por tiempo

STOPPED=0
RUNNING=1

#en web el mixer corre en el hilo principal: si python se para, el mixer tambien.
#por eso no vale el reloj y se cuentan los bloques que va pidiendo el navegador
CONTADOR_JS="""
(function(){
  var a=Module.SDL2 && Module.SDL2.audio && Module.SDL2.audio.scriptProcessorNode;
  if(!a) return 0;
  if(!a.cinta_contador){
    var f=a.onaudioprocess;
    window.cinta_bloques=0;
    window.cinta_bloque=a.bufferSize;
    a.onaudioprocess=function(e){ f.call(this,e); window.cinta_bloques+=1; };
    a.cinta_contador=true;
    //con la pestaña oculta no hay frames: se para el audio para que la cinta no repita
    document.addEventListener("visibilitychange",function(){
      var c=Module.SDL2.audioContext;
      if(!c) return;
      if(document.hidden){ c.suspend(); } else { c.resume(); }
    });
  }
  return 1;
})()
"""

def contador_web():
    #(bloques procesados, muestras por bloque) o None si el audio aun no ha arrancado
    import platform
    if not platform.window.eval(CONTADOR_JS):
        return None
    return int(platform.window.cinta_bloques),int(platform.window.cinta_bloque)

class Muestra:
    #lleva pegado al final un trozo de su inicio: leer n valores desde cualquier punto es un corte, sin dar la vuelta
    def __init__(self,datos,extra):
        self.largo=len(datos)
        veces=extra//self.largo+2
        self.datos=np.tile(datos,veces)[:self.largo+extra]

    def leer(self,pos,n):
        p=pos%self.largo
        if p+n<=len(self.datos):
            return self.datos[p:p+n]
        #cola larga (frames muy lentos): dando las vueltas que hagan falta
        return np.take(self.datos[:self.largo],np.arange(p,p+n),mode="wrap")

def load_muestras():
    #con pygame vienen convertidas a la frecuencia del mixer (en web 48 kHz). Solo el canal izquierdo
    sr,_,canales=pygame.mixer.get_init()
    extra=int(COLA*sr)+1
    muestras=[]
    for rpm in rpms:
        sonido=pygame.mixer.Sound(str(BASE/f"sound/motor_{rpm}.wav"))
        datos=np.frombuffer(sonido.get_raw(),dtype=np.int16).reshape(-1,canales)
        muestras.append(Muestra(datos[:,0].astype(np.float32)/32768.0,extra))
    return muestras


class Rampa:
    #valor que va de ini a fin en 'largo' muestras. 'hecho' son las ya recorridas hasta E
    def __init__(self,valor):
        self.ini=valor
        self.fin=valor
        self.largo=1
        self.hecho=1

    def valor(self):
        t=min(1.0,self.hecho/self.largo)
        return self.ini+(self.fin-self.ini)*t

    def ir_a(self,fin,largo):
        self.ini=self.valor()
        self.fin=fin
        self.largo=max(1,largo)
        self.hecho=0

    def fijar(self,valor):
        self.ini=valor
        self.fin=valor
        self.hecho=self.largo

    def activa(self):
        return self.hecho<self.largo

    def avanzar(self,d):
        self.hecho=min(self.largo,self.hecho+d)

    def aplicar(self,x,desde):
        #x multiplicado por la rampa, con x empezando en E+desde. Solo se calcula el tramo que aun cambia
        r=min(self.largo-self.hecho-desde,len(x))
        y=x*self.fin
        if r>0:
            a=self.ini+(self.fin-self.ini)*(self.hecho+desde)/self.largo
            b=self.ini+(self.fin-self.ini)*(self.hecho+desde+r)/self.largo
            y[:r]=x[:r]*np.linspace(a,b,r,endpoint=False,dtype=np.float32)
        return y


class EngineSound:
    #un Sound en bucle (la cinta) que se escribe por delante de donde lee el mixer.
    #L: donde lee el mixer. E: desde donde se escribe. El estado guardado es el de E.
    #set_pitch y set_pan solo apuntan el objetivo; actualizar() escribe, una vez por frame
    def __init__(self,canal,muestras,volumen):
        self.canal=pygame.mixer.Channel(canal)
        self.muestras=muestras
        self.ganancia=volumen
        self.num_muestras=len(muestras)
        self.sr=pygame.mixer.get_init()[0]
        self.n_cinta=int(LARGO_CINTA*self.sr)
        self.n_cola_min=int(COLA*self.sr)
        self.n_cola=self.n_cola_min
        self.n_margen=int(MARGEN*self.sr)
        self.n_cola_max=self.n_cinta-self.n_margen-int(0.1*self.sr)
        self.t_ultimo=0.0
        self.n_fundido=int(FUNDIDO*self.sr)
        self.n_pan=int(RAMPA_PAN*self.sr)
        self.sonido=pygame.mixer.Sound(buffer=bytes(self.n_cinta*4))
        self.cinta=np.frombuffer(memoryview(self.sonido).cast("B"),dtype=np.int16).reshape(-1,2)
        #rampa de 0 a 1 del cruce, calculada una vez
        self.t_cruce=np.linspace(0.0,1.0,self.n_fundido,endpoint=False,dtype=np.float32)
        self.estado=STOPPED
        self.sonando=False      # la cinta esta en el canal
        self.t0=0.0
        self.bloque0=0
        self.e=0                # posicion de E en muestras desde el play
        self.escrito=0          # hasta donde hay audio escrito
        self.actual=0
        self.pos=0              # posicion en la muestra actual, en E
        self.vieja=None         # muestra que se esta apagando en un cruce
        self.pos_vieja=0
        self.cruce=0            # muestras recorridas del cruce
        self.fin_parada=0
        self.tono=0.0
        self.volumen=Rampa(0.0) # arranque y parada
        self.izq=Rampa(1.0)
        self.der=Rampa(1.0)
        self.pan_obj=None
        self.pan_inicial=True
        self.cambio=False       # hay que reescribir la cola desde E

    def start(self,tono=0.0):
        self.estado=RUNNING
        self.tono=tono
        self.cinta[:]=0
        self.actual=self.muestra_de(tono)
        self.pos=0
        self.vieja=None
        self.volumen=Rampa(0.0)
        self.volumen.ir_a(1.0,self.n_fundido)
        self.pan_inicial=True
        self.pan_obj=None
        #E empieza ya en el margen: la rampa de entrada tiene que quedar por delante de E
        self.e=self.n_margen
        self.escrito=self.n_margen
        #la cinta se relanza en cada start: L vuelve a 0
        self.canal.play(self.sonido,loops=-1)
        self.sonando=True
        self.t0=time.perf_counter()
        self.t_ultimo=self.t0
        if WEB:
            c=contador_web()
            if c is not None:
                self.bloque0=c[0]
        self.cambio=True

    def stop(self,ms=1500):
        if self.estado==STOPPED:
            return
        self.estado=STOPPED
        self.avanzar()
        self.volumen.ir_a(0.0,int(ms/1000.0*self.sr))
        self.fin_parada=self.e+self.volumen.largo
        self.cambio=True

    def set_pan(self,izq,der):
        #distancia y lado de los rivales
        self.pan_obj=(izq,der)

    def set_pitch(self,tono):
        self.tono=tono

    def actualizar(self):
        if not self.sonando:
            return
        ahora=time.perf_counter()
        hueco=ahora-self.t_ultimo
        self.t_ultimo=ahora
        self.n_cola=min(self.n_cola_max,max(self.n_cola_min,int(hueco*COLA_HUECO*self.sr)))
        self.avanzar()
        if self.estado==RUNNING:
            if self.pan_obj is not None:
                izq,der=self.pan_obj
                if self.pan_inicial:
                    self.izq.fijar(izq)
                    self.der.fijar(der)
                    self.pan_inicial=False
                    self.cambio=True
                elif abs(izq-self.izq.fin)>0.002 or abs(der-self.der.fin)>0.002:
                    self.izq.ir_a(izq,self.n_pan)
                    self.der.ir_a(der,self.n_pan)
                    self.cambio=True
            if self.vieja is None:
                muestra=self.muestra_de(self.tono)
                if muestra>self.actual+1:
                    muestra=self.actual+1
                elif muestra<self.actual-1:
                    muestra=self.actual-1
                if muestra!=self.actual:
                    self.cruzar(muestra)
        elif self.leer_l()>=self.fin_parada:
            #el mixer ya ha pasado el final de la rampa de parada
            self.canal.stop()
            self.sonando=False
            return
        self.escribir()

    def cruzar(self,muestra):
        #la nueva arranca alineada con la vieja a mitad del cruce
        m=self.n_fundido//2
        largo_v=self.muestras[self.actual].largo
        largo_n=self.muestras[muestra].largo
        u=((self.pos+m)%largo_v)/largo_v
        self.vieja=self.actual
        self.pos_vieja=self.pos
        self.actual=muestra
        self.pos=int(round(u*largo_n-m))%largo_n
        self.cruce=0
        self.cambio=True

    def leer_l(self):
        #posicion del mixer en la cinta
        if WEB:
            c=contador_web()
            if c is not None:
                return (c[0]-self.bloque0)*c[1]
        return int((time.perf_counter()-self.t0)*self.sr)

    def avanzar(self):
        #lleva el estado hasta la E de ahora
        d=self.leer_l()+self.n_margen-self.e
        if d<=0:
            return
        self.e+=d
        self.pos=(self.pos+d)%self.muestras[self.actual].largo
        if self.vieja is not None:
            self.cruce+=d
            if self.cruce>=self.n_fundido:
                self.vieja=None
            else:
                self.pos_vieja=(self.pos_vieja+d)%self.muestras[self.vieja].largo
        self.volumen.avanzar(d)
        self.izq.avanzar(d)
        self.der.avanzar(d)
        if self.e>self.escrito:
            #el frame llego tarde y el mixer ya ha leido toda la cola
            self.cambio=True

    def escribir(self):
        #nunca se acorta lo escrito: si una cola larga sigue por delante, se reescribe entera
        hasta=max(self.e+self.n_cola,self.escrito)
        if self.cambio:
            desde=0
        else:
            #sin cambios lo escrito vale: solo se alarga la cola
            desde=self.escrito-self.e
        n=hasta-self.e-desde
        if n<=0:
            return
        self.poner(self.e+desde,self.generar(desde,n))
        self.escrito=hasta
        self.cambio=False

    def generar(self,desde,n):
        #audio desde E+desde, con el estado de E
        s=self.muestras[self.actual].leer(self.pos+desde,n)
        if self.vieja is not None:
            #en el tramo del cruce: vieja + (nueva - vieja) * t
            c=self.cruce+desde
            r=min(self.n_fundido-c,n)
            if r>0:
                v=self.muestras[self.vieja].leer(self.pos_vieja+desde,r)
                s=s.copy()
                s[:r]=v+(s[:r]-v)*self.t_cruce[c:c+r]
        s=self.volumen.aplicar(s,desde)
        salida=np.empty((n,2),dtype=np.float32)
        salida[:,0]=self.izq.aplicar(s,desde)
        salida[:,1]=self.der.aplicar(s,desde)
        salida*=32767.0*self.ganancia
        np.clip(salida,-32767.0,32767.0,out=salida)
        return salida.astype(np.int16)

    def poner(self,inicio,datos):
        #escribe en la cinta dando la vuelta si hace falta
        i=inicio%self.n_cinta
        n=len(datos)
        primero=min(n,self.n_cinta-i)
        self.cinta[i:i+primero]=datos[:primero]
        if primero<n:
            self.cinta[0:n-primero]=datos[primero:]

    def muestra_de(self,tono):
        #muestra que corresponde a un tono normalizado 0..1
        tono=max(0.0, min(1.0, tono))
        min_rpm=rpms[0]
        max_rpm=rpms[self.num_muestras-1]
        rpm=min_rpm+(max_rpm-min_rpm)*tono
        if rpm>=max_rpm:
            return self.num_muestras-1
        for i in range(self.num_muestras-1):
            if rpms[i]<=rpm and rpms[i+1]>rpm:
                return i
        return 0