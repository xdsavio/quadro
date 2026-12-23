"""Navegação e edição em lote da biblioteca."""
import asyncio
import catalogo
import media
import ipad
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget,
    QHeaderView, QTableWidgetItem, QLineEdit, QPushButton, QSpinBox, QMessageBox)


class Collections:
    def leave_group(self):
        self.active_group = None
        self.search.clear()
        self.draw()

    def select_card(self, item):
        if 'members' not in item:
            return self.details(item)
        self.active_group = item['group']
        self.search.clear()
        self.draw()

    def arrange(self, data, query):
        self.groupbar.hide()
        if self.active_group and not self.grouping.isChecked():
            self.active_group = None
        group = None
        if self.grouping.isChecked():
            grouped = catalogo.groups(data)
            if self.active_group:
                group = next((g for g in grouped if g.get('group') == self.active_group), None)
                if not group:
                    self.active_group = None
            if group:
                data = group['members']
                self.groupbar.show()
                self.groupname.setText(group['title'])
                gaps = group['missing']
                message = ', '.join(f'{n:02}' for n in gaps)
                self.gaps.setText(('Faltam ' + message[:30] + ('…' if len(message)>30 else '')) if gaps else '')
                self.gaps.setToolTip(message)
            elif not query:
                data = grouped
        filtered = [i for i in data if query in (i['name']+' '+i['title']).casefold()]
        self.for_edit = [i for item in filtered for i in item.get('members', [item])]
        self.edit_many.setVisible(bool(self.for_edit) and (self.page in (1,3) or
                                  self.page==2 and self.info.get('direct', False)))
        self.edit_many.setEnabled(not self.busy)
        dup = catalogo.repeated(self.for_edit)
        self.duplicates.setVisible(bool(dup))
        self.duplicates.setToolTip('\n'.join(' / '.join(i['title'] for i in row) for row in dup))
        return filtered

    def rename_many(self):
        if not self.for_edit or self.busy:
            return
        data = sorted(self.for_edit, key=lambda i: (catalogo.key((catalogo.issue(i['title']) or [i['title']])[0]), catalogo.number(i)))
        dialog = QDialog(self)
        dialog.setWindowTitle('Renomear em lote')
        dialog.resize(740, 510)
        box = QVBoxLayout(dialog)
        tools = QHBoxLayout()
        series = QLineEdit()
        series.setPlaceholderText('Nome da série')
        start = QSpinBox()
        start.setRange(0, 9999)
        start.setValue(1)
        start.setPrefix('Nº ')
        number = QPushButton('Numerar')
        auto = QPushButton('Sugerir nomes')
        for widget in (series, start, number, auto):
            tools.addWidget(widget)
        box.addLayout(tools)
        table = QTableWidget(len(data), 2)
        table.verticalHeader().setDefaultSectionSize(46)
        table.setHorizontalHeaderLabels(['Título atual', 'Novo título'])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        before = []
        for i, item in enumerate(data):
            from pathlib import Path
            old = item.get('raw_title') or Path(item['name']).stem
            before.append(old)
            cell = QTableWidgetItem(old)
            cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
            table.setItem(i,0,cell)
            table.setCellWidget(i,1,QLineEdit(old))
        box.addWidget(table)
        def fill(automatic):
            if not automatic and not series.text().strip():
                return series.setFocus()
            chosen = sorted({c.row() for c in table.selectedIndexes()}) or range(len(data))
            for offset, i in enumerate(chosen):
                text = catalogo.suggest(before[i]) if automatic else f'{series.text().strip()} - {start.value()+offset:02}'
                table.cellWidget(i,1).setText(text)
        number.clicked.connect(lambda:fill(False))
        auto.clicked.connect(lambda:fill(True))
        footer = QHBoxLayout()
        cancel = QPushButton('Cancelar')
        cancel.clicked.connect(dialog.reject)
        save = QPushButton('Salvar alterações')
        save.setObjectName('main')
        footer.addStretch()
        footer.addWidget(cancel)
        footer.addWidget(save)
        box.addLayout(footer)
        plan = []
        def confirm():
            rows = [(old,table.cellWidget(i,1).text().strip()) for i,old in enumerate(before)]
            from pathlib import Path
            existing = [it.get('title') or Path(it['name']).stem for it in self.items if it['area']==data[0]['area']]
            try:
                catalogo.validate_plan(rows,existing,media.valid)
            except ValueError as exc:
                QMessageBox.warning(dialog,'Renomear',str(exc))
                return
            for item,(old,new) in zip(data,rows):
                if old!=new:
                    plan.append((dict(item,title=old),new))
            dialog.accept()
        save.clicked.connect(confirm)
        if not dialog.exec() or not plan:
            return
        uid = self.info['uid']
        def rename(report):
            done = 0
            for item,new in plan:
                report(f'Renomeando {done+1} de {len(plan)}')
                try:
                    asyncio.run(ipad.rename(uid,item,new))
                except Exception as exc:
                    raise ValueError(f'{done} de {len(plan)} alterações confirmadas. Parei em {item["title"]}.\n{exc}') from exc
                done += 1
        def failed(msg):
            QMessageBox.warning(self,'Renomeação interrompida',msg)
            self.sync()
        self.task(rename,lambda _:self.sync(),failed)
