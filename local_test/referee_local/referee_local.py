# Copyright 1996-2023 Cyberbotics Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# LOCAL: Bu dosya controllers/referee/referee.py dosyasının (cyberbotics/wrestling@7670ede) kopyasıdır.
# LOCAL: Kural kodu (coverage, KO sayacı, kazanan kararı) değiştirilmedi. "# LOCAL" ile işaretli
# LOCAL: satırlar eklendi: sonucu JSON dosyasına yazmak, isteğe bağlı yörünge kaydı, real-time modu
# LOCAL: ve maç sonunda Webots'u kapatmak. Ayarlar ortam değişkenleriyle gelir (aşağıda).

"""Referee supervisor controller for the Robot Wrestling Tournament."""

import csv  # LOCAL
import json  # LOCAL
import math
import os
import time
from time import monotonic  # LOCAL: run() içinde `time` adı yerel değişken olduğu için
from controller import Supervisor

RESULT_FILE = os.environ.get('WRESTLING_RESULT_FILE')  # LOCAL: sonuç JSON dosyasının yolu
TRAJ_FILE = os.environ.get('WRESTLING_TRAJ_FILE')  # LOCAL: varsa 10 Hz kafa konumu CSV'si
REALTIME = os.environ.get('WRESTLING_REALTIME') == '1'  # LOCAL: resmi koşudaki animator gibi real-time
START_DELAY = float(os.environ.get('WRESTLING_START_DELAY', '3'))  # LOCAL: resmi CI hakemi de 3 sn bekler
QUIT = os.environ.get('WRESTLING_QUIT', '1') == '1'  # LOCAL: maç bitince Webots'u kapat


class Referee (Supervisor):
    def init(self):
        # create an array of size [3][10] filled in with zeros
        self.digit = [[0] * 10 for i in range(3)]
        for j in range(3):
            for i in range(10):
                self.digit[j][i] = self.getDevice('digit ' + str(j) + str(i))
        self.current_digit = [0, 0, 0]  # 0:00
        self.robot = [0] * 2
        self.robot[0] = self.getFromDef('WRESTLER_RED').getFromProtoDef('HEAD_SLOT')
        self.robot[1] = self.getFromDef('WRESTLER_BLUE').getFromProtoDef('HEAD_SLOT')
        self.min = [[0] * 3 for i in range(2)]
        self.max = [[0] * 3 for i in range(2)]
        for i in range(2):
            self.min[i] = self.robot[i].getPosition()
            self.max[i] = self.robot[i].getPosition()
        self.coverage = [0] * 2
        self.ko_count = [0] * 2
        self.stats = [{'ko_max_ms': 0, 'falls': 0, 'down_ms': 0, 'left_ring': False,  # LOCAL
                       'below': False, 'final_head': None} for i in range(2)]  # LOCAL

    def display_time(self, minutes, seconds):
        for j in range(3):
            self.digit[j][self.current_digit[j]].setPosition(1000)  # far away, not visible
        self.current_digit[0] = minutes
        self.current_digit[1] = seconds // 10
        self.current_digit[2] = seconds % 10
        for j in range(3):
            self.digit[j][self.current_digit[j]].setPosition(0)  # visible

    def update_stats(self, i, position, time_step):  # LOCAL: kurala etkisi yok, sadece ölçüm
        stats = self.stats[i]  # LOCAL
        below = position[2] < 0.45  # LOCAL: hakemin "yerde" eşiği
        if below and not stats['below']:  # LOCAL: ayaktan yere her geçiş bir düşme
            stats['falls'] += 1  # LOCAL
        stats['below'] = below  # LOCAL
        if below:  # LOCAL
            stats['down_ms'] += time_step  # LOCAL
        if abs(position[0]) > 1 or abs(position[1]) > 1:  # LOCAL: kafa ringin karesi dışında
            stats['left_ring'] = True  # LOCAL
        stats['ko_max_ms'] = max(stats['ko_max_ms'], self.ko_count[i])  # LOCAL
        stats['final_head'] = position  # LOCAL

    def write_result(self, names, time, performance, reason, both_ko, wall_s):  # LOCAL
        complete = time > 3 * 60 * 1000 or self.ko_count[0] > 10000 or self.ko_count[1] > 10000  # LOCAL
        result = {  # LOCAL
            'complete': complete,  # LOCAL: False ise Webots maç bitmeden kapandı
            'winner': 'red' if performance == 1 else 'blue',  # LOCAL
            'reason': reason,  # LOCAL: 'ko' ya da 'coverage'
            'both_ko': both_ko,  # LOCAL
            'end_time_s': time / 1000,  # LOCAL
            'wall_s': round(wall_s, 3),  # LOCAL
            'rt_factor': round(time / 1000 / wall_s, 3) if wall_s > 0 else None,  # LOCAL
            'realtime': REALTIME,  # LOCAL
        }  # LOCAL
        for i, color in enumerate(('red', 'blue')):  # LOCAL
            stats = self.stats[i]  # LOCAL
            result[color] = {  # LOCAL
                'name': names[i],  # LOCAL
                'coverage': self.coverage[i],  # LOCAL
                'ko_max_ms': stats['ko_max_ms'],  # LOCAL
                'falls': stats['falls'],  # LOCAL
                'down_s': stats['down_ms'] / 1000,  # LOCAL
                'left_ring': stats['left_ring'],  # LOCAL
                'final_head': stats['final_head'],  # LOCAL
            }  # LOCAL
        temporary = RESULT_FILE + '.tmp'  # LOCAL: yarım dosya okunmasın diye önce geçici dosya
        with open(temporary, 'w', encoding='utf-8') as f:  # LOCAL
            json.dump(result, f, indent=2)  # LOCAL
        os.replace(temporary, RESULT_FILE)  # LOCAL

    def run(self, CI):
        # Performance output used by automated CI script
        game_duration = 3 * 60 * 1000  # a game lasts 3 minutes
        # retrieves the WorldInfo.basicTimeTime (ms) from the world file
        time_step = int(self.getBasicTimeStep())
        time = 0
        seconds = -1
        participant = os.environ['PARTICIPANT_NAME'] if 'PARTICIPANT_NAME' in os.environ else 'Participant'
        opponent = os.environ['OPPONENT_NAME'] if 'OPPONENT_NAME' in os.environ else 'Opponent'
        self.setLabel(0, '█' * 100, 0, 0, 0.1, 0xffffff, 0.3, 'Lucida Console')
        self.setLabel(1, '█' * 100, 0, 0.048, 0.1, 0xffffff, 0.3, 'Lucida Console')
        self.setLabel(2, participant, 0.01, 0.003, 0.08, 0xff0000, 0, 'Arial')
        self.setLabel(3, opponent, 0.01, 0.051, 0.08, 0x0000ff, 0, 'Arial')
        coverage_labels = [''] * 2
        traj_file = open(TRAJ_FILE, 'w', newline='', encoding='utf-8') if TRAJ_FILE else None  # LOCAL
        traj = csv.writer(traj_file) if traj_file else None  # LOCAL
        if traj:  # LOCAL
            traj.writerow(['t', 'red_x', 'red_y', 'red_z', 'blue_x', 'blue_y', 'blue_z'])  # LOCAL
        positions = [None, None]  # LOCAL
        wall_start = monotonic()  # LOCAL
        while True:
            if time % (1000) == 0:
                s = int(time / 1000) % 60
                if seconds != s:
                    seconds = s
                    minutes = int(time / 60000)
                    self.display_time(minutes, seconds)
            box = [0] * 3
            for i in range(2):
                position = self.robot[i].getPosition()
                other_height = self.robot[1 if i == 0 else 0].getPosition()[2]
                color = 0xff0000 if i == 0 else 0x0000ff
                if abs(position[0]) < 1 and abs(position[1]) < 1:  # inside the ring
                    coverage = 0
                    for j in range(2):
                        if position[j] < self.min[i][j]:
                            self.min[i][j] = position[j]
                        elif position[j] > self.max[i][j]:
                            self.max[i][j] = position[j]
                        box[j] = self.max[i][j] - self.min[i][j]
                        coverage += box[j] * box[j]
                    coverage = math.sqrt(coverage)
                    self.coverage[i] = coverage
                    string = '{:.3f}'.format(coverage)
                    if string != coverage_labels[i]:
                        self.setLabel(4 + i, string, 0.8, 0.003 + 0.048 * i, 0.08, color, 0, 'Arial')
                    coverage_labels[i] = string
                # position of the head below threshold (0.45) or outside the stage or in the sky (likely exploded)
                if position[2] < other_height and (position[2] < 0.45 or
                                                   abs(position[0]) > 1 or
                                                   abs(position[1]) > 1 or
                                                   position[2] > 1.05):
                    self.ko_count[i] = self.ko_count[i] + time_step
                elif position[2] > 0.45:
                    self.ko_count[i] = 0
                counter = 10 - self.ko_count[i] // 1000
                string = '' if self.ko_count[i] == 0 else str(counter) if counter > 0 else 'KO'
                ko_color = color if position[2] < other_height else 0x808080
                self.setLabel(6 + i, string, 0.7 - len(string) * 0.01, 0.003 + 0.048 * i, 0.08, ko_color, 0, 'Arial')
                self.update_stats(i, position, time_step)  # LOCAL
                positions[i] = position  # LOCAL
            if traj and time % 100 == 0:  # LOCAL: 10 Hz
                traj.writerow(['{:.2f}'.format(time / 1000)] +  # LOCAL
                              ['{:.4f}'.format(v) for p in positions for v in p])  # LOCAL

            if self.step(time_step) == -1 or time > game_duration or self.ko_count[0] > 10000 or self.ko_count[1] > 10000:
                break
            time += time_step
        wall_s = monotonic() - wall_start  # LOCAL
        if traj_file:  # LOCAL
            traj_file.close()  # LOCAL
        both_ko = False  # LOCAL
        if self.ko_count[0] > 10000 and self.ko_count[0] > self.ko_count[1]:
            print('Red is KO. Blue wins!')
            performance = 0
            reason = 'ko'  # LOCAL
        elif self.ko_count[1] > 10000 and self.ko_count[1] > self.ko_count[0]:
            print('Blue is KO. Red wins!')
            performance = 1
            reason = 'ko'  # LOCAL
        else:
            reason = 'coverage'  # LOCAL
            if self.ko_count[0] > 10000:
                print('Both robots are KO! Coverage rule applies.')
                both_ko = True  # LOCAL
            if self.coverage[0] > self.coverage[1]:
                print('Red wins coverage: %s > %s' % (self.coverage[0], self.coverage[1]))
                performance = 1
            else:  # in case of coverage equality, blue wins
                print('Blue wins coverage: %s >= %s' % (self.coverage[1], self.coverage[0]))
                performance = 0
        self.setLabel(7 - performance, 'WIN', 0.673, 0.051 - 0.048 * performance,
                      0.08, 0x0000ff if performance == 0 else 0xff0000, 0, 'Arial')
        if RESULT_FILE:  # LOCAL
            self.write_result((participant, opponent), time, performance, reason, both_ko, wall_s)  # LOCAL
        if QUIT:  # LOCAL: Webots kapanmadan önce son print satırlarını okuyabilsin diye
            self.step(100)  # LOCAL: sonuç zaten belli ve yazıldı; bu adımın karara etkisi yok
        if CI:
            self.step(3000)  # wait 3 seconds to display the result
            self.animationStopRecording()  # stop the recording of the animation
            self.step(time_step)
            print(f'performance:{performance}')


# create the referee instance and run main loop
CI = os.environ.get("CI")
referee = Referee()
referee.init()
if REALTIME:  # LOCAL: resmi koşuda animator supervisor'ı simülasyonu real-time moda alıyordu
    referee.simulationSetMode(referee.SIMULATION_MODE_REAL_TIME)  # LOCAL
if CI:
    time.sleep(3)  # leave some time for extern controllers to start-up and connect
else:  # LOCAL
    time.sleep(START_DELAY)  # LOCAL: controller'lar (numpy, cv2 importları) açılana kadar bekle
referee.run(CI)
if CI:
    referee.simulationSetMode(referee.SIMULATION_MODE_PAUSE)
if QUIT:  # LOCAL
    referee.simulationQuit(0)  # LOCAL: Webots'u 0 çıkış koduyla kapat
    del referee  # LOCAL: Webots belgesi: quit'ten sonra robot temizlenmeli (Python'da yıkıcı)
