import pygame
import math
import sys
import time
from Rutas import BASE

# tiempo que hay que dejar en silencio un canal antes de cambiarle la muestra:
# al menos un bloque del mixer (4096 muestras en la web, 512 en escritorio)
if sys.platform == "emscripten":
    ESPERA_CAMBIO = 0.05 #0.12
else:
    ESPERA_CAMBIO = 0.0 #0.02

MUESTRAS_POR_SEGUNDO=10

class EngineSound:
    def __init__(self):
        pygame.mixer.set_reserved(2)
        self.canal_alto=pygame.mixer.Channel(0)
        self.canal_bajo=pygame.mixer.Channel(1)
        self.rpms=(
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
        )
        self.num_muestras=len(self.rpms)
        self.muestras=[]
        self.load_muestras()

    def start(self):
        self.pos=0.0
        self.current_muestra=0
        self.next_muestra=0
        self.tiempo_cambio=0.0
        self.t_anterior=time.perf_counter()
        #rranca los canales en el mínimo de rpm
        self.canal_bajo.set_volume(1.0)
        self.canal_bajo.play(self.muestras[0],loops=-1)
        self.canal_bajo.set_volume(1.0)
        self.canal_alto.set_volume(0.0)
        self.canal_alto.play(self.muestras[1],loops=-1)
        self.canal_alto.set_volume(0.0)

    def stop(self):
        self.canal_alto.fadeout(1500)
        self.canal_bajo.fadeout(1500)


    def load_muestras(self):
        rpm=[]
        for i in range(self.num_muestras):
            rpm=self.rpms[i]
            self.muestras.append(pygame.mixer.Sound(str(BASE/f"sound/motor_{rpm}.wav")))



    def swap(self):
        #cambio la muestra
        if self.current_muestra<self.next_muestra:
            temp=self.canal_bajo
            self.canal_bajo=self.canal_alto
            self.canal_alto=temp
            self.canal_alto.set_volume(0.0)
            self.canal_alto.play(self.muestras[self.next_muestra+1], loops=-1)
        else:
            temp=self.canal_alto
            self.canal_alto=self.canal_bajo
            self.canal_bajo=temp
            self.canal_bajo.set_volume(0.0)
            self.canal_bajo.play(self.muestras[self.next_muestra], loops=-1)
        self.current_muestra = self.next_muestra


    def set_pitch(self,tono):
        new_tono=max(0.0, min(1.0, tono))
        t=time.perf_counter()
        dt=t-self.t_anterior
        self.t_anterior=t

        if self.tiempo_cambio>0.0:
            if dt<self.tiempo_cambio:
                self.tiempo_cambio-=dt
            else:
                self.tiempo_cambio=0.0
                self.swap()
        if self.tiempo_cambio==0.0:


            min_rpm=self.rpms[0]
            max_rpm=self.rpms[self.num_muestras-1]

            #convierto el tono normalizado a rpm
            rpm=min_rpm+(max_rpm-min_rpm)*new_tono

            #busco el par donde encaja el tono
            muestra=0
            if rpm==self.rpms[self.num_muestras-1]:
                muestra=self.num_muestras-2
                t=0.99
            else:
                for i in range(self.num_muestras-1):
                    if self.rpms[i]<=rpm and self.rpms[i+1]>rpm:
                        muestra=i
                        #calculo el punto entre las muestras
                        low_m=self.rpms[i]
                        high_m=self.rpms[i+1]
                        t=(rpm-low_m)/(high_m-low_m)
                        break


            pos=muestra+t

            dif=min(MUESTRAS_POR_SEGUNDO*dt,0.5)
            

            if pos-self.pos > dif:
                pos=self.pos+dif
            elif pos-self.pos < -dif:
                pos=self.pos-dif

            self.pos=pos
            muestra=int(pos)
            t=pos-muestra

            #cambio de muestra
            if muestra!=self.current_muestra:
                #si baja silencia el alto
                if muestra<self.current_muestra:
                    self.canal_alto.set_volume(0.0)
                    self.canal_bajo.set_volume(1.0)
                else:
                    self.canal_alto.set_volume(1.0)
                    self.canal_bajo.set_volume(0.0)
                self.tiempo_cambio=ESPERA_CAMBIO
                self.next_muestra=muestra
                if self.tiempo_cambio==0.0:
                    self.swap()

            if muestra==self.current_muestra:

                #calculo sus volumenes
                vol_bajo = math.cos(t * math.pi / 2)
                vol_alto = math.sin(t * math.pi / 2)

                self.canal_bajo.set_volume(vol_bajo)
                self.canal_alto.set_volume(vol_alto)

        



