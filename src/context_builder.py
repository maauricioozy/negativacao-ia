"""
Módulo para construir contexto do cliente a partir do Google Drive.
Lê resumos de Zoom e conversas de WhatsApp para alimentar a IA.
Adaptado do DriveContextReader de ai_context.py.
"""
import os
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build


class ContextBuilder:
    """Lê contexto de reuniões e conversas do Google Drive"""

    SCOPES = [
        'https://www.googleapis.com/auth/drive.readonly',
    ]

    def __init__(self, credentials_file: str):
        credentials = Credentials.from_service_account_file(
            credentials_file, scopes=self.SCOPES
        )
        self.service = build('drive', 'v3', credentials=credentials)
        self._folder_cache = {}

    def _find_folder_id(self, folder_name: str, parent_id: str = None) -> Optional[str]:
        cache_key = f"{parent_id}:{folder_name}"
        if cache_key in self._folder_cache:
            return self._folder_cache[cache_key]

        query = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        if parent_id:
            query += f" and '{parent_id}' in parents"

        results = self.service.files().list(
            q=query, fields="files(id, name)", pageSize=5
        ).execute()

        files = results.get('files', [])
        folder_id = files[0]['id'] if files else None
        self._folder_cache[cache_key] = folder_id
        return folder_id

    def _list_files(self, folder_id: str) -> List[Dict]:
        query = f"'{folder_id}' in parents and trashed = false"
        results = self.service.files().list(
            q=query,
            fields="files(id, name, createdTime, modifiedTime)",
            orderBy="name desc",
            pageSize=50
        ).execute()
        return results.get('files', [])

    def _read_file(self, file_id: str) -> str:
        content = self.service.files().get_media(fileId=file_id).execute()
        if isinstance(content, bytes):
            return content.decode('utf-8', errors='replace')
        return str(content)

    def get_zoom_summaries(self, client_folder: str, root_folder: str,
                           days_back: int = 30, max_meetings: int = 3,
                           max_chars: int = 2000) -> str:
        """Busca resumos de reuniões Zoom dos últimos N dias"""
        try:
            root_id = self._find_folder_id(root_folder)
            if not root_id:
                return ""

            client_id = self._find_folder_id(client_folder, root_id)
            if not client_id:
                return ""

            zoom_id = self._find_folder_id("Reunioes Zoom", client_id)
            if not zoom_id:
                return ""

            files = self._list_files(zoom_id)
            if not files:
                return ""

            cutoff = datetime.now() - timedelta(days=days_back)
            recent = []

            for f in files:
                match = re.match(r'^(\d{4}-\d{2}-\d{2})', f['name'])
                if not match:
                    continue
                file_date = datetime.strptime(match.group(1), '%Y-%m-%d')
                if file_date >= cutoff:
                    recent.append({'id': f['id'], 'name': f['name'], 'date': file_date})

            recent.sort(key=lambda x: x['date'], reverse=True)
            recent = recent[:max_meetings]

            parts = []
            for f in recent:
                try:
                    content = self._read_file(f['id'])
                    if len(content) > max_chars:
                        content = content[:max_chars] + "..."
                    parts.append(f"### {f['date'].strftime('%d/%m/%Y')} - {f['name'].replace('.md', '')}\n{content}")
                except Exception:
                    continue

            return '\n\n'.join(parts) if parts else ""

        except Exception as e:
            print(f"  [AVISO] Zoom para {client_folder}: {e}")
            return ""

    def get_whatsapp_messages(self, client_folder: str, root_folder: str,
                              days_back: int = 30, max_chars: int = 3000) -> str:
        """Busca conversas WhatsApp dos últimos N dias"""
        try:
            root_id = self._find_folder_id(root_folder)
            if not root_id:
                return ""

            client_id = self._find_folder_id(client_folder, root_id)
            if not client_id:
                return ""

            whatsapp_id = self._find_folder_id("WhatsApp", client_id)
            if not whatsapp_id:
                return ""

            files = self._list_files(whatsapp_id)
            if not files:
                return ""

            cutoff = datetime.now() - timedelta(days=days_back)
            sources = {}

            for f in files:
                name = f['name']
                if not name.endswith('.txt'):
                    continue

                if 'privado' in name.lower():
                    match_name = re.search(r'privado[_-](.+?)\.txt$', name, re.IGNORECASE)
                    if match_name:
                        contact = match_name.group(1).replace('-', ' ').replace('_', ' ').title()
                        source_label = f"[PRIVADO - {contact}]"
                    else:
                        source_label = "[PRIVADO]"
                elif 'grupo' in name.lower():
                    match_name = re.search(r'grupo[_-](.+?)\.txt$', name, re.IGNORECASE)
                    if match_name:
                        group = match_name.group(1).replace('-', ' ').replace('_', ' ').title()
                        source_label = f"[GRUPO - {group}]"
                    else:
                        source_label = "[GRUPO]"
                else:
                    source_label = "[CONVERSA]"

                if source_label not in sources:
                    sources[source_label] = []

                try:
                    content = self._read_file(f['id'])
                except Exception:
                    continue

                for line in content.split('\n'):
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith('---') or line.startswith('conversa:') or line.startswith('tipo:'):
                        continue

                    match = re.match(r'\[(\d{2}/\d{2}/\d{4})[,\s]', line)
                    if not match:
                        continue

                    try:
                        msg_date = datetime.strptime(match.group(1), '%d/%m/%Y')
                        if msg_date >= cutoff:
                            if 'criou este grupo' in line or 'criptografia' in line or 'omitido' in line.lower():
                                continue
                            sources[source_label].append(line)
                    except ValueError:
                        continue

            if not any(sources.values()):
                return ""

            result_parts = []
            for source_label, messages in sources.items():
                if not messages:
                    continue
                source_text = '\n'.join(messages)
                if len(source_text) > max_chars:
                    source_text = source_text[-max_chars:]
                    first_nl = source_text.find('\n')
                    if first_nl > 0:
                        source_text = source_text[first_nl + 1:]
                result_parts.append(f"\n### {source_label}\n{source_text}")

            return '\n'.join(result_parts)

        except Exception as e:
            print(f"  [AVISO] WhatsApp para {client_folder}: {e}")
            return ""

    def build_context(self, client_folder: str, root_folder: str) -> dict:
        """
        Constrói contexto completo do cliente para a IA.

        Returns:
            dict com 'zoom' e 'whatsapp' como strings
        """
        zoom = self.get_zoom_summaries(client_folder, root_folder)
        whatsapp = self.get_whatsapp_messages(client_folder, root_folder)

        return {
            'zoom': zoom or "Nenhuma reunião recente encontrada.",
            'whatsapp': whatsapp or "Nenhuma conversa recente encontrada.",
        }
