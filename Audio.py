import pygame
from Rutas import BASE
from EngineSound import EngineSound

class Audio:
    def __init__(self):
        # Canales simultáneos para SFX
        pygame.mixer.set_num_channels(16)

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

        self.musica=str(base/"sound/music.ogg")

        #sonido
        self.engine = EngineSound()

    def playMusic(self):
        pygame.mixer.music.load(self.musica)
        pygame.mixer.music.set_volume(0.8)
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
