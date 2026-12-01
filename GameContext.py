import pygame
from MapGenerator import MapGenerator
from Escenario import RecursosEscenario,Bosque,DesiertoRoca,Pradera,Noche,Playa
from Road import Road,LineProfile
from Camera import Camera
from Player import Player
from VisualObjProfile import VisualObjProfile
from FrameData import FrameData
from Estados import *
from CircuitParser import CircuitParser
from Rutas import BASE

class GameContext:


    def __init__(self,screen:pygame.Surface,root,gen_scale=1.0):
        self.gen_scale=gen_scale
        self.root=root
        self.screen=screen
        self.road=Road()
        self.frame_data=FrameData()
        self.camera=Camera(self)
        self.player=Player(self)
        self.keys=None
        self.default_profile=None
        self.checkpoints=None
        self.recursos_escenario=RecursosEscenario(self)
        self.escenarios={
            "bosque": Bosque(self,self.recursos_escenario),
            "desierto_roca": DesiertoRoca(self,self.recursos_escenario),
            "pradera": Pradera(self,self.recursos_escenario),
            "noche": Noche(self,self.recursos_escenario),
            "playa": Playa(self,self.recursos_escenario),
        }
        self.escenario=self.escenarios["bosque"]

        #circuit - hay que fijarlo antes de createMap, que ya lo usa
        self.base_circuitos = BASE
        self.parser = None
        self.gen_circuito = None
        self.next_circuit = None

        self.createMap(self.escenario)
        self.estado=NONE
        #stuck
        self.stuck_time=0.0
        #inicio
        self.countdown=0.0
        #game data
        self.timer=70.0
        self.score=0
        self.stage=1
        self.escenario.streamer.actualizar(self.road,self.road.segments[0].z)
        self.escenario.streamer.procesarCompleto()


    def createMap(self, escenario):
        R = 0.05
        R_HARD = 0.07
        L = -0.05
        L_HARD = -0.07

        HILL = 0.01
        DOWN = -0.01
        HILL_HARD = 0.014
        DOWN_HARD = -0.014
        MapGenerator.setProfile(escenario)

        default_profile=VisualObjProfile()
        self.default_profile=default_profile
        #sombra estrecha
        default_profile.shadow_color=(0,0,0)
        default_profile.shadow_alpha=80
        default_profile.shadow_width_factor=1.4
        default_profile.shadow_height=0.2
        default_profile.collide_radius=0.07
        default_profile.collide_radius2=0.07*0.07

        poste_profile=VisualObjProfile()
        #sombra ancha
        poste_profile.shadow_color=(0,0,0)
        poste_profile.shadow_alpha=80
        poste_profile.shadow_width_factor=2.0
        poste_profile.shadow_height=0.2
        poste_profile.shadow_offset_z=-0.01
        poste_profile.collide_radius=0.05
        poste_profile.collide_radius2=0.05*0.05

        piedra_profile=VisualObjProfile()
        piedra_profile.collide_radius=0.15
        piedra_profile.collide_radius2=0.15*0.15


        checkpoint_profile=VisualObjProfile()
        #sombra ancha
        checkpoint_profile.shadow_color=(0,0,0)
        checkpoint_profile.shadow_alpha=80
        checkpoint_profile.shadow_width_factor=1.3
        checkpoint_profile.shadow_height=0.3
        checkpoint_profile.shadow_offset_z=0.1


        valla_profile=VisualObjProfile()
        valla_profile.collide_radius=0.12
        valla_profile.collide_radius2=0.12*0.12

        poste_cable_profile=VisualObjProfile()
        poste_cable_profile.collide_radius=0.05
        poste_cable_profile.collide_radius2=0.05*0.05
        poste_cable_profile.cable=True
        poste_cable_profile.cable_alto=0.665
        poste_cable_profile.cable_dx=[-0.079,0.079]
        poste_cable_profile.cable_flecha=0.15
        poste_cable_profile.cable_vano=6.0
        poste_cable_profile.cable_color=(40,34,30)

        farola_profile=VisualObjProfile()
        farola_profile.shadow_color=(0,0,0)
        farola_profile.shadow_alpha=80
        farola_profile.shadow_width_factor=1.4
        farola_profile.shadow_height=0.2
        farola_profile.collide_radius=0.07
        farola_profile.collide_radius2=0.07*0.07
        farola_profile.luz=True
        farola_profile.luz_ancho=1.3
        farola_profile.luz_alto=0.1
        farola_profile.luz_hacia_centro=0.25
        farola_profile.luz_escalones=[(1.0,0.2),(0.7,0.35),(0.4,0.5)]        

        palmera_profile=VisualObjProfile()
        palmera_profile.shadow_color=(0,0,0)
        palmera_profile.shadow_alpha=80
        palmera_profile.shadow_width_factor=1.4
        palmera_profile.shadow_height=0.2
        palmera_profile.shadow_offset_x=-0.3
        palmera_profile.collide_radius=0.07
        palmera_profile.collide_radius2=0.07*0.07

        MapGenerator.setObjProfile(default_profile)

        discontinua_blanca = LineProfile(grosor=0.03, offset=0, freq=2, color=[(255,255,255),None])
        continua_blanca = LineProfile(grosor=0.02, offset=0, freq=1, color=[(255,255,255)])
        discontinua_arena = LineProfile(grosor=0.03, offset=0, freq=2, color=[(232,217,160),None])
        continua_arena = LineProfile(grosor=0.02, offset=0, freq=1, color=[(232,217,160)])
        discontinua_amarilla = LineProfile(grosor=0.03, offset=0, freq=2, color=[(242,196,64),None])
        continua_amarilla = LineProfile(grosor=0.03, offset=0, freq=1, color=[(242,196,64)])

        parser = CircuitParser(
            self,
            curves={"CR": R, "CL": L, "CHR": R_HARD, "CHL": L_HARD, "CF": 0.05},
            heights={"H": HILL, "D": DOWN, "HH": HILL_HARD, "DH": DOWN_HARD},
            profiles={
                "default": default_profile,
                "poste": poste_profile,
                "piedra": piedra_profile,
                "checkpoint": checkpoint_profile,
                "valla": valla_profile,
                "poste_cable": poste_cable_profile,
                "farola": farola_profile,
                "palmera": palmera_profile
            },
            line_profiles={
                "discontinua_blanca": discontinua_blanca,
                "continua_blanca": continua_blanca,
                "discontinua_arena": discontinua_arena,
                "continua_arena": continua_arena,
                "discontinua_amarilla": discontinua_amarilla,
                "continua_amarilla": continua_amarilla,
                "piano_relieve": LineProfile(grosor=0.05, offset=0, freq=2, color=[(196,190,178),(150,48,42)]),            },
            scene_profiles=self.escenarios
        )
        self.parser=parser

        parser.load(str(self.base_circuitos / "circuits/circuit1.jsonl"))

        objects = parser.objects
        self.checkpoints = parser.checkpoints


        objects.sort(key=lambda obj: obj.z)

        self.road.objects=objects
            


    
    def changeStatus(self,estado):
        if estado == STUCK:
            self.player.reset()
            self.stuck_time=0.0
        elif estado == STARTING:
            self.countdown=3.00
            self.root.audio.playSound("321go")
        elif estado == GAMEOVER_FINAL:
            self.root.audio.playSound("gameover")
            self.root.audio.stopMusic()
        elif estado == FINISH:
            self.player.reset()
            self.root.audio.stopMusic()

        self.estado=estado

    def add_bumps(self, repeats=3, segments=4, slope=0.025, w=1.0):
        for _ in range(repeats):
            self.road.add(
                MapGenerator.pattern(0.0, slope, segments, w, w)
            )

            self.road.add(
                MapGenerator.pattern(0.0, -slope, segments, w, w)
            )


    def vegetacion(self,objects,tramo,x,step_x,step_z,offset_z,number,objeto,side=0):
            
        obj=objects
        for i in range(number):
            obj = MapGenerator.objects(
                obj,
                tramo,
                objeto,
                step=step_z, offset=offset_z, x=x+i*step_x
                ,collidable=False, side=side
            )
            obj = MapGenerator.objects(
                obj,
                tramo,
                objeto,
                step=step_z, offset=offset_z, x=-x-i*step_x
                ,collidable=False, side=side
            )
        return obj

    def bosque(
        self,
        objects,
        tramo,
        x,
        step_x=1.0,
        step_z=1.0,
        offset_z=0.0,
        number=1,
        objeto="",
        random_x=0.0,
        random_step=0.0,
        side=0
    ):
        obj = objects

        for i in range(number):
            obj = MapGenerator.objects(
                obj,
                tramo,
                objeto,
                step_z,
                offset_z,
                x + i * step_x,
                random_x=random_x,
                random_step=random_step,
                collidable=True,
                side=side
            )

            obj = MapGenerator.objects(
                obj,
                tramo,
                objeto,
                step_z,
                offset_z,
                -x - i * step_x,
                random_x=-random_x,
                random_step=random_step,
                collidable=True,
                side=side
            )

        return obj

