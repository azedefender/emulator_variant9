"""
Эмулятор оболочки — вариант 9
Запускается как:
python emulator.py --vfs path_to_zip [--script path_to_script]
"""

import argparse
import shlex
import sys
import zipfile
import os
from datetime import datetime


# ====== Узел виртуальной файловой системы (файл или директория) ======
class VFSNode:
    def __init__(self, name, is_dir=False, content=b''):
        self.name = name              # имя файла/директории
        self.is_dir = is_dir          # True, если это директория
        self.content = content        # содержимое файла (байты)
        self.children = {}            # для директорий: словарь дочерних узлов
        self.parent = None            # ссылка на родителя

    def add_child(self, node):
        """Добавить дочерний элемент к директории"""
        node.parent = self
        self.children[node.name] = node

    def get_path(self):
        """Вернуть полный путь от корня до текущего узла"""
        parts = []
        node = self
        while node and node.name != '':
            parts.append(node.name)
            node = node.parent
        return '/' + '/'.join(reversed(parts))


# ====== Виртуальная файловая система (загружается из ZIP) ======
class VFS:
    def __init__(self, name='(empty)'):
        self.root = VFSNode('', is_dir=True)  # корень VFS
        self.name = name                      # имя VFS (обычно имя ZIP)

    def load_from_zip(self, zip_path):
        """Загрузить структуру из ZIP-архива"""
        if not os.path.exists(zip_path):
            raise FileNotFoundError(f'ZIP not found: {zip_path}')
        try:
            with zipfile.ZipFile(zip_path, 'r') as z:
                for info in z.infolist():
                    path = info.filename.rstrip('/')
                    parts = [p for p in path.split('/') if p]
                    cur = self.root
                    for i, part in enumerate(parts):
                        last = (i == len(parts) - 1)
                        if last and not info.is_dir():
                            # если файл — читаем содержимое
                            data = z.read(info.filename)
                            node = VFSNode(part, is_dir=False, content=data)
                            cur.add_child(node)
                        else:
                            # если директория
                            if part not in cur.children:
                                node = VFSNode(part, is_dir=True)
                                cur.add_child(node)
                            cur = cur.children[part]
            self.name = os.path.basename(zip_path)
        except zipfile.BadZipFile:
            raise ValueError('Неверный формат ZIP-файла')

    def get_node(self, path, cwd=None):
        """Получить узел по пути (относительному или абсолютному)"""
        if path == '' or path == '.':
            return cwd or self.root
        if path.startswith('/'):
            cur = self.root
            parts = [p for p in path.split('/') if p]
        else:
            cur = cwd or self.root
            parts = [p for p in path.split('/') if p]
        for p in parts:
            if p == '.':
                continue
            if p == '..':
                if cur.parent:
                    cur = cur.parent
                continue
            if not cur.is_dir or p not in cur.children:
                return None
            cur = cur.children[p]
        return cur

    def mkdir(self, path, cwd=None):
        """Создать директорию (в памяти)"""
        if path.startswith('/'):
            cur = self.root
            parts = [p for p in path.split('/') if p]
        else:
            cur = cwd or self.root
            parts = [p for p in path.split('/') if p]
        for p in parts:
            if p not in cur.children:
                node = VFSNode(p, is_dir=True)
                cur.add_child(node)
            cur = cur.children[p]
        return cur


# ====== Эмулятор командной оболочки ======
class Emulator:
    def __init__(self, vfs: VFS):
        self.vfs = vfs
        self.cwd = vfs.root  # текущая директория (начало — корень)

    def prompt(self):
        """Формирует приглашение к вводу"""
        return f"{self.vfs.name}:{self.cwd.get_path()}$ "

    def parse(self, line):
        """Разбор строки на команду и аргументы (с поддержкой кавычек)"""
        try:
            parts = shlex.split(line)
            return parts
        except Exception as e:
            raise ValueError('Ошибка разбора аргументов: ' + str(e))

    def run_line(self, line, echo_input=False):
        """Выполнить одну строку команды"""
        line = line.strip()
        if not line:
            return
        if echo_input:
            print('> ' + line)
        try:
            parts = self.parse(line)
        except ValueError as e:
            print('Parse error:', e)
            return
        cmd = parts[0]
        args = parts[1:]
        try:
            if cmd == 'ls':
                self.cmd_ls(args)
            elif cmd == 'cd':
                self.cmd_cd(args)
            elif cmd == 'exit':
                print('exit')
                sys.exit(0)
            elif cmd == 'tail':
                self.cmd_tail(args)
            elif cmd == 'date':
                self.cmd_date(args)
            elif cmd == 'mkdir':
                self.cmd_mkdir(args)
            elif cmd == 'cat':
                self.cmd_cat(args)
            else:
                print(f'Unknown command: {cmd}')
        except Exception as e:
            print('Error:', e)

    # ===== Реализация команд =====

    def cmd_ls(self, args):
        """Вывести список файлов/директорий"""
        path = args[0] if args else '.'
        node = self.vfs.get_node(path, cwd=self.cwd)
        if node is None:
            print('ls: no such file or directory')
            return
        if node.is_dir:
            for name, child in sorted(node.children.items()):
                suffix = '/' if child.is_dir else ''
                print(name + suffix)
        else:
            print(node.name)

    def cmd_cd(self, args):
        """Смена директории"""
        if not args:
            self.cwd = self.vfs.root
            return
        path = args[0]
        node = self.vfs.get_node(path, cwd=self.cwd)
        if node is None or not node.is_dir:
            print('cd: no such directory')
            return
        self.cwd = node

    def cmd_tail(self, args):
        """Вывести последние N строк файла"""
        n = 10
        file_arg = None
        i = 0
        while i < len(args):
            if args[i] == '-n' and i + 1 < len(args):
                try:
                    n = int(args[i+1])
                except:
                    print('tail: invalid number')
                    return
                i += 2
            else:
                file_arg = args[i]
                i += 1
        if not file_arg:
            print('tail: missing file')
            return
        node = self.vfs.get_node(file_arg, cwd=self.cwd)
        if node is None or node.is_dir:
            print('tail: no such file')
            return
        text = node.content.decode(errors='replace').splitlines()
        for line in text[-n:]:
            print(line)

    def cmd_date(self, args):
        """Вывести текущую дату и время"""
        print(datetime.now().isoformat(' ', 'seconds'))

    def cmd_mkdir(self, args):
        """Создать директорию"""
        if not args:
            print('mkdir: missing operand')
            return
        path = args[0]
        node = self.vfs.mkdir(path, cwd=self.cwd)
        print('mkdir:', node.get_path())

    def cmd_cat(self, args):
        """Вывести содержимое файла"""
        if not args:
            print('cat: missing file')
            return
        node = self.vfs.get_node(args[0], cwd=self.cwd)
        if node is None or node.is_dir:
            print('cat: no such file')
            return
        print(node.content.decode(errors='replace'))


# ===== Основной REPL-цикл =====
def run_repl(em: Emulator, start_script=None):
    """Запуск цикла: выполнение стартового скрипта и переход в интерактивный режим"""
    if start_script:
        if not os.path.exists(start_script):
            print('Start script not found:', start_script)
        else:
            print('Executing start script:', start_script)
            with open(start_script, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.rstrip('\n')
                    stripped = line.strip()
                    if not stripped or stripped.startswith('#'):
                        continue
                    em.run_line(line, echo_input=True)
    try:
        while True:
            try:
                prompt = em.prompt()
                line = input(prompt)
            except EOFError:
                print('\nexit')
                break
            em.run_line(line)
    except SystemExit:
        pass


# ===== Аргументы командной строки =====
def build_argparser():
    """Создание парсера аргументов"""
    p = argparse.ArgumentParser(description='Эмулятор оболочки — Вариант 9')
    p.add_argument('--vfs', required=True, help='Путь к ZIP-файлу VFS')
    p.add_argument('--script', help='Путь к стартовому скрипту')
    return p


# ===== Точка входа =====
def main():
    parser = build_argparser()
    args = parser.parse_args()
    vfs = VFS()
    try:
        vfs.load_from_zip(args.vfs)
    except Exception as e:
        print('Failed to load VFS:', e)
        sys.exit(1)
    em = Emulator(vfs)
    run_repl(em, start_script=args.script)


if __name__ == '__main__':
    main()
