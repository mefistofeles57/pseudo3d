import pygame
import math
import time
from Rutas import BASE
from EngineSound import EngineSound,load_muestras
from Object import Object


V_REFERENCIA=17.0       # velocidad que equivale al tono maximo
K_DOPPLER=0.03          # cuanto sube/baja el tono por unidad de velocidad de acercamiento
VOLUMEN_RIVALES=0.7
VOLUMEN_MOTOR=0.7
VOLUMEN_MUSICA=0.6
RADIO_AUDIBLE=12.0      # a esta distancia el volumen llega a 0
ATENUACION_DETRAS=0.5   # los que ya has adelantado suenan menos
R_ASIGNAR=10.0          # se asigna voz a un rival por debajo de esta distancia
R_LIBERAR=14.0          # y se le quita por encima de esta (margen para que no entre y salga)
FUNDIDO_SALIDA=150      # ms para silenciar una voz que se libera o se cambia de rival
PAUSA_ROBO=0.5          # segundos minimos entre quitar una voz a un rival para darsela a otro

class VozRival:
    def __init__(self,motor):
        self.motor=motor
        self.rival=None
        self.pendiente=None     # rival que la usara cuando acabe el fundido de salida
        self.libre_en=0.0       # hasta este instante la voz se esta silenciando


class Audio:
    def __init__(self):
        # Canales simultáneos para SFX
        pygame.mixer.set_num_channels(16)
        pygame.mixer.set_reserved(4)

        base=BASE

        self.sounds = {
            "derrape": pygame.mixer.Sound(str(base/"sound/derrape.wav")),
            "321go": pygame.mixer.Sound(str(base/"sound/321go.wav")),
            "checkpoint": pygame.mixer.Sound(str(base/"sound/checkpoint.wav")),
            "freno": pygame.mixer.Sound(str(base/"sound/freno.wav")),
            "crash": pygame.mixer.Sound(str(base/"sound/crash.wav")),
            "gameover": pygame.mixer.Sound(str(base/"sound/gameover.wav")),
            "hierba": pygame.mixer.Sound(str(base/"sound/hierba.wav")),
            "marcha": pygame.mixer.Sound(str(base/"sound/marcha.wav")),
            "choque": pygame.mixer.Sound(str(base/"sound/choque.wav"))
        }
        self.sounds["derrape"].set_volume(0.5)
        self.sounds["freno"].set_volume(0.2)
        self.sounds["hierba"].set_volume(0.3)
        self.sounds["choque"].set_volume(0.5)
        self.sounds["gameover"].set_volume(0.2)
        self.sounds["321go"].set_volume(0.6)
        self.sounds["checkpoint"].set_volume(0.7)
        self.sounds["crash"].set_volume(0.8)

        self.musica=str(base/"sound/music.ogg")

        #sonido motor
        muestras=load_muestras()
        self.engine = EngineSound(0,muestras,VOLUMEN_MOTOR)
        #voces para los motores de los rivales (su volumen va en pan_rival)
        self.voces=[VozRival(EngineSound(1,muestras,1.0)),
                    VozRival(EngineSound(2,muestras,1.0)),
                    VozRival(EngineSound(3,muestras,1.0))]
        self.ultimo_robo=0.0


    def playMusic(self):
        pygame.mixer.music.load(self.musica)
        pygame.mixer.music.set_volume(VOLUMEN_MUSICA)
        pygame.mixer.music.play(loops=-1)

    def stopMusic(self):
        pygame.mixer.music.fadeout(1500)

    def playSound(self, sound, once=True):
        sonido=self.sounds[sound]
        if sonido.get_num_channels() == 0:
            if once:
                sonido.play()
            else:
                sonido.play(loops=-1)

    def stopSound(self, sound):
        sonido = self.sounds[sound]
        sonido.fadeout(80)

    def stopAudio(self):
        pygame.mixer.stop()
        pygame.mixer.music.stop()


    def distancia_rival(self,rival,context):
        player=context.player
        dz=rival.z-player.z
        dx=(rival.x_rel+rival.x_shift_actual(context))-(player.x_rel+player.x_shift_actual(context))
        return dz,dx,math.hypot(dz,dx)

    def tono_rival(self,rival,player):
        #tono por velocidad y masa, mas el efecto doppler
        if rival.z>=player.z:
            lado=1.0
        else:
            lado=-1.0
        acercamiento=(player.speed-rival.speed)*lado
        return (rival.speed/V_REFERENCIA)*math.sqrt(rival.masa)+K_DOPPLER*acercamiento

    def pan_rival(self,dz,dx,dist):
        vol=max(0.0,1.0-dist/RADIO_AUDIBLE)*VOLUMEN_RIVALES
        if dz<0:
            vol=vol*ATENUACION_DETRAS
        p=max(-1.0,min(1.0,dx/2.4))
        izq=vol*min(1.0,1.0-p)
        der=vol*min(1.0,1.0+p)
        return izq,der

    def liberar(self,voz,ahora):
        voz.motor.stop(FUNDIDO_SALIDA)
        voz.rival=None
        voz.libre_en=ahora+FUNDIDO_SALIDA/1000

    def actualizar_rivales(self,context):
        ahora=time.perf_counter()
        player=context.player
        #liberar las voces de rivales muertos o que se han alejado
        for voz in self.voces:
            if voz.rival is not None:
                if voz.rival.dead:
                    self.liberar(voz,ahora)
                else:
                    dz,dx,dist=self.distancia_rival(voz.rival,context)
                    if dist>R_LIBERAR:
                        self.liberar(voz,ahora)
        #voces que terminaron de silenciarse y tienen un rival esperando
        for voz in self.voces:
            if voz.pendiente is not None and ahora>=voz.libre_en:
                if not voz.pendiente.dead:
                    voz.rival=voz.pendiente
                    voz.motor.start(self.tono_rival(voz.rival,player))
                voz.pendiente=None
        #candidatos: rivales vivos y cercanos sin voz, del mas cercano al mas lejano
        ocupados=[]
        for voz in self.voces:
            ocupados.append(voz.rival)
            ocupados.append(voz.pendiente)
        candidatos=[]
        for o in context.frame_data.tempobjbuffer:
            if o.type==Object.CAR and not o.dead and o not in ocupados:
                dz,dx,dist=self.distancia_rival(o,context)
                if dist<R_ASIGNAR:
                    candidatos.append((dist,o))
        candidatos.sort(key=lambda c: c[0])
        for dist,rival in candidatos:
            libre=None
            for voz in self.voces:
                if voz.rival is None and voz.pendiente is None and ahora>=voz.libre_en:
                    libre=voz
                    break
            if libre is not None:
                libre.rival=rival
                libre.motor.start(self.tono_rival(rival,player))
                continue
            #sin voces libres: se le quita la voz al mas lejano si este esta claramente mas cerca
            if ahora-self.ultimo_robo<PAUSA_ROBO:
                break
            lejana=None
            d_lejana=0.0
            for voz in self.voces:
                if voz.rival is not None:
                    d=self.distancia_rival(voz.rival,context)[2]
                    if d>d_lejana:
                        lejana=voz
                        d_lejana=d
            if lejana is not None and dist<d_lejana*0.7:
                self.liberar(lejana,ahora)
                lejana.pendiente=rival
                self.ultimo_robo=ahora
            break
        #tono, volumen y lado de las voces asignadas
        for voz in self.voces:
            if voz.rival is not None:
                dz,dx,dist=self.distancia_rival(voz.rival,context)
                voz.motor.set_pitch(self.tono_rival(voz.rival,player))
                izq,der=self.pan_rival(dz,dx,dist)
                voz.motor.set_pan(izq,der)

    def parar_rivales(self):
        ahora=time.perf_counter()
        for voz in self.voces:
            if voz.rival is not None:
                self.liberar(voz,ahora)
            voz.pendiente=None

    def actualizar(self):
        #una vez por frame: los motores escriben su cinta
        self.engine.actualizar()
        for voz in self.voces:
            voz.motor.actualizar()