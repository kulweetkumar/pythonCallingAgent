import os
import asyncio
import tempfile
import numpy as np
from datetime import datetime
from gtts import gTTS
from livekit import rtc, api
from pydub import AudioSegment
from utils.livekit_client import get_livekit_client
from utils.call_logger import log_call_event
from models.sip_models import SIPCallRequest
import logging
import aiohttp

logger = logging.getLogger(__name__)

class SIPService:
    def __init__(self):
        self.active_tasks = set()
        self.call_start_times = {}
        self.conversation_logs = {}
        self.user_audio_queues = {}
        self.active_calls = set()

    async def make_sip_call(self, data: SIPCallRequest):
        """Create SIP call"""
        room_name = data.room_name
        phone_number = data.phone_number
        
        # Initialize conversation log and audio queue for this room
        self.conversation_logs[room_name] = []
        self.user_audio_queues[room_name] = asyncio.Queue()
        self.active_calls.add(room_name)
        
        client = get_livekit_client()
        
        request = api.CreateSIPParticipantRequest(
            room_name=room_name,
            sip_trunk_id=os.getenv("SIP_OUTBOUND_TRUNK_ID"),
            sip_call_to=phone_number,
            participant_identity=data.participant_identity,
            wait_until_answered=True
        )
        
        try:
            await client.sip.create_sip_participant(request)
            self.call_start_times[room_name] = datetime.utcnow()
            
            log_call_event("CALL_ACCEPTED", room_name, phone_number)
            
            return {"success": True, "result": f"SIP participant joined room {room_name}"}
            
        except Exception as e:
            error_str = str(e).lower()
            self.active_calls.discard(room_name)
            
            if "404" in error_str or "not found" in error_str:
                error_msg = "Phone number not found or invalid"
                log_call_event("CALL_FAILED", room_name, phone_number, error=error_msg)
                return {"success": False, "error": error_msg, "error_code": "NOT_FOUND"}
            
            elif "busy" in error_str or "486" in error_str:
                error_msg = "Phone number is busy"
                log_call_event("CALL_DECLINED", room_name, phone_number, reason=error_msg)
                return {"success": False, "error": error_msg, "error_code": "BUSY"}
            
            elif "decline" in error_str or "603" in error_str:
                error_msg = "Call was declined by the user"
                log_call_event("CALL_DECLINED", room_name, phone_number, reason=error_msg)
                return {"success": False, "error": error_msg, "error_code": "DECLINED"}
            
            elif "timeout" in error_str or "408" in error_str:
                error_msg = "Call timeout - no answer"
                log_call_event("CALL_FAILED", room_name, phone_number, error=error_msg)
                return {"success": False, "error": error_msg, "error_code": "TIMEOUT"}
            
            else:
                error_msg = "Call failed - unable to connect"
                log_call_event("CALL_FAILED", room_name, phone_number, error=str(e))
                return {"success": False, "error": error_msg, "error_code": "FAILED"}
    
    def end_call(self, room_name: str, phone_number: str):
        """End call and log duration with full conversation"""
        duration = 0
        if room_name in self.call_start_times:
            duration = (datetime.utcnow() - self.call_start_times[room_name]).total_seconds()
            del self.call_start_times[room_name]
        
        self.active_calls.discard(room_name)
        conversation = self.conversation_logs.get(room_name, [])
        
        log_call_event(
            "CALL_ENDED", 
            room_name, 
            phone_number, 
            duration_seconds=duration,
            conversation=conversation
        )
        
        # Clean up
        if room_name in self.conversation_logs:
            del self.conversation_logs[room_name]
        if room_name in self.user_audio_queues:
            del self.user_audio_queues[room_name]

    async def transcribe_audio(self, audio_file: str) -> str:
        """Transcribe audio using available STT service"""
        try:
            # Try OpenAI Whisper
            openai_key = os.getenv("OPENAI_API_KEY")
            if openai_key:
                return await self._transcribe_openai_whisper(audio_file, openai_key)
            
            # Try Deepgram
            deepgram_key = os.getenv("DEEPGRAM_API_KEY")
            if deepgram_key:
                return await self._transcribe_deepgram(audio_file, deepgram_key)
            
            logger.warning("No transcription API key found")
            return ""
        
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            return ""
    
    async def _transcribe_openai_whisper(self, audio_file: str, api_key: str) -> str:
        """Transcribe using OpenAI Whisper API"""
        try:
            url = "https://api.openai.com/v1/audio/transcriptions"
            
            async with aiohttp.ClientSession() as session:
                with open(audio_file, 'rb') as f:
                    data = aiohttp.FormData()
                    data.add_field('file', f, filename='audio.mp3', content_type='audio/mpeg')
                    data.add_field('model', 'whisper-1')
                    
                    headers = {'Authorization': f'Bearer {api_key}'}
                    
                    async with session.post(url, data=data, headers=headers, timeout=15) as response:
                        if response.status == 200:
                            result = await response.json()
                            return result.get('text', '').strip()
                        else:
                            error_text = await response.text()
                            logger.error(f"OpenAI Whisper API error: {response.status} - {error_text}")
                            return ""
        
        except Exception as e:
            logger.error(f"Error with OpenAI Whisper: {e}")
            return ""
    
    async def _transcribe_deepgram(self, audio_file: str, api_key: str) -> str:
        """Transcribe using Deepgram API"""
        try:
            url = "https://api.deepgram.com/v1/listen?model=nova-2&smart_format=true"
            
            async with aiohttp.ClientSession() as session:
                with open(audio_file, 'rb') as f:
                    audio_data = f.read()
                    
                    headers = {
                        'Authorization': f'Token {api_key}',
                        'Content-Type': 'audio/mpeg'
                    }
                    
                    async with session.post(url, data=audio_data, headers=headers, timeout=15) as response:
                        if response.status == 200:
                            result = await response.json()
                            transcript = result.get('results', {}).get('channels', [{}])[0].get('alternatives', [{}])[0].get('transcript', '').strip()
                            return transcript
                        else:
                            error_text = await response.text()
                            logger.error(f"Deepgram API error: {response.status} - {error_text}")
                            return ""
        
        except Exception as e:
            logger.error(f"Error with Deepgram: {e}")
            return ""

    async def generate_ai_response(self, room_name: str, user_message: str) -> str:
        """Generate AI response based on conversation context"""
        try:
            conversation_history = self.conversation_logs.get(room_name, [])
            return await self._intelligent_response(user_message, conversation_history)
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return "I'm still here. What would you like to talk about?"

    async def _intelligent_response(self, user_message: str, history: list) -> str:
        """Intelligent context-aware conversation responses"""
        user_lower = user_message.lower()
        turn_count = len([h for h in history if h['speaker'] == 'user'])
        
        # Get last agent message for context
        last_agent_msg = ""
        for entry in reversed(history):
            if entry['speaker'] == 'agent':
                last_agent_msg = entry['text'].lower()
                break
        
        # Greetings
        if any(word in user_lower for word in ['hello', 'hi', 'hey', 'good morning', 'good afternoon']):
            if turn_count <= 1:
                return "Hello! It's great to talk with you. How can I help you today?"
            else:
                return "Yes, I'm here! What can I do for you?"
        
        # Positive responses
        elif any(word in user_lower for word in ['good', 'fine', 'great', 'well', 'perfect']):
            if 'how are you' in last_agent_msg or 'doing' in last_agent_msg:
                return "That's wonderful to hear! What brings you here today?"
            else:
                return "Great! Is there anything else I can help you with?"
        
        # Help requests
        elif any(word in user_lower for word in ['help', 'support', 'assist', 'need']):
            return "I'm here to help! Can you tell me more about what you need?"
        
        # Order inquiries
        elif any(word in user_lower for word in ['order', 'delivery', 'shipping', 'track']):
            return "I can help you with order information. Do you have an order number handy?"
        
        # Thanks/Gratitude
        elif any(word in user_lower for word in ['thank', 'thanks', 'appreciate']):
            if turn_count > 3:
                return "You're very welcome! It was my pleasure helping you. Have a wonderful day!"
            else:
                return "You're welcome! Is there anything else I can assist you with?"
        
        # Confirmation
        elif any(word in user_lower for word in ['yes', 'yeah', 'sure', 'okay']):
            if 'anything else' in last_agent_msg:
                return "Perfect! What else would you like to know?"
            else:
                return "Wonderful! How else can I help you today?"
        
        # Denial
        elif any(word in user_lower for word in ['no', 'nope', 'nothing']):
            if 'anything else' in last_agent_msg:
                return "Alright! Well, it was nice talking with you. Have a great day!"
            else:
                return "I understand. Is there something else I can help you with?"
        
        # Default responses
        else:
            responses = [
                "I understand. Can you tell me more about that?",
                "That's interesting. What else would you like to discuss?",
                "I see what you mean. How can I help you with that?",
                "Got it. Is there something specific you need assistance with?"
            ]
            return responses[turn_count % len(responses)]

    def log_conversation(self, room_name: str, speaker: str, text: str):
        """Log conversation to in-memory store"""
        if room_name not in self.conversation_logs:
            self.conversation_logs[room_name] = []
        
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "speaker": speaker,
            "text": text
        }
        
        self.conversation_logs[room_name].append(entry)
        logger.info(f"[{room_name}] {speaker.upper()}: {text}")

    def text_to_audio_file(self, text: str, lang: str = 'en') -> str:
        """Generate audio file from text"""
        tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tts = gTTS(text, lang=lang)
        tts.save(tmp_file.name)
        return tmp_file.name

    async def send_audio_to_livekit(self, room_name: str, audio_file: str, text: str = None):
        """Send audio file to LiveKit room and log agent speech"""
        try:
            if not os.path.exists(audio_file):
                raise FileNotFoundError(f"Audio file not found: {audio_file}")
            
            # Log agent's speech
            if text:
                self.log_conversation(room_name, "agent", text)
            
            # Convert MP3 to PCM
            audio = await asyncio.to_thread(self._convert_audio, audio_file)
            
            # Connect to LiveKit
            room = rtc.Room()
            
            token = api.AccessToken(
                os.getenv("LIVEKIT_API_KEY"),
                os.getenv("LIVEKIT_API_SECRET")
            )
            token.with_identity("ai-agent").with_name("AI Agent").with_grants(
                api.VideoGrants(room_join=True, room=room_name)
            )
            jwt_token = token.to_jwt()
            
            await room.connect(os.getenv("LIVEKIT_URL"), jwt_token)
            
            # Create and publish audio track
            source = rtc.AudioSource(48000, 1)
            track = rtc.LocalAudioTrack.create_audio_track("agent-voice", source)
            options = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
            await room.local_participant.publish_track(track, options)
            
            # Stream audio
            await self._stream_audio(source, audio, 48000, 1)
            
            await asyncio.sleep(0.5)
            await room.disconnect()
            
        except Exception as e:
            logger.error(f"Error sending audio: {e}")
            raise
    
    def _convert_audio(self, audio_file: str) -> np.ndarray:
        """Convert audio file to PCM samples"""
        audio = AudioSegment.from_mp3(audio_file)
        audio = audio.set_frame_rate(48000).set_channels(1).set_sample_width(2)
        return np.array(audio.get_array_of_samples(), dtype=np.int16)
    
    async def _stream_audio(self, source: rtc.AudioSource, samples: np.ndarray, sample_rate: int, num_channels: int):
        """Stream audio samples to LiveKit"""
        samples_per_channel = int(sample_rate * 0.02)
        
        for i in range(0, len(samples), samples_per_channel):
            chunk = samples[i:i + samples_per_channel]
            if len(chunk) < samples_per_channel:
                chunk = np.pad(chunk, (0, samples_per_channel - len(chunk)))
            
            frame = rtc.AudioFrame.create(sample_rate, num_channels, samples_per_channel)
            frame_data = np.frombuffer(frame.data, dtype=np.int16)
            np.copyto(frame_data, chunk)
            
            await source.capture_frame(frame)
            await asyncio.sleep(0.02)

    async def listen_for_user_audio(self, room_name: str):
        """Listen for user audio in the room and transcribe it"""
        try:
            room = rtc.Room()
            
            token = api.AccessToken(
                os.getenv("LIVEKIT_API_KEY"),
                os.getenv("LIVEKIT_API_SECRET")
            )
            token.with_identity("transcription-service").with_name("Transcription Service").with_grants(
                api.VideoGrants(room_join=True, room=room_name)
            )
            jwt_token = token.to_jwt()
            
            await room.connect(os.getenv("LIVEKIT_URL"), jwt_token)
            
            # Buffer to collect audio chunks
            audio_buffer = []
            last_process_time = asyncio.get_event_loop().time()
            audio_stream = None
            
            @room.on("track_subscribed")
            def on_track_subscribed(track: rtc.RemoteAudioTrack, publication, participant: rtc.RemoteParticipant):
                if track.kind == rtc.TrackKind.KIND_AUDIO and participant.identity != "ai-agent":
                    logger.info(f"Subscribed to audio track from {participant.identity}")
                    
                    # Create audio stream from track
                    nonlocal audio_stream
                    audio_stream = rtc.AudioStream(track)
                    
                    # Start processing audio frames in background
                    asyncio.create_task(self._process_audio_stream(audio_stream, audio_buffer, room_name))
            
            # Keep listening until call ends
            while room_name in self.active_calls:
                current_time = asyncio.get_event_loop().time()
                
                # Process every 3 seconds if there's audio
                if audio_buffer and (current_time - last_process_time) >= 3.0:
                    last_process_time = current_time
                    
                    # Combine buffer and save to temp file
                    combined_audio = np.concatenate(audio_buffer)
                    audio_buffer.clear()
                    
                    # Only process if there's significant audio
                    if len(combined_audio) > 24000:  # ~0.5 seconds at 48kHz
                        # Convert to audio file
                        tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
                        audio_segment = AudioSegment(
                            combined_audio.tobytes(),
                            frame_rate=48000,
                            sample_width=2,
                            channels=1
                        )
                        audio_segment.export(tmp_file.name, format="mp3")
                        
                        # Transcribe
                        transcription = await self.transcribe_audio(tmp_file.name)
                        
                        if transcription and len(transcription) > 3:
                            # Log user's message
                            self.log_conversation(room_name, "user", transcription)
                            
                            # Add to queue for AI response
                            await self.user_audio_queues[room_name].put(transcription)
                        
                        # Cleanup
                        os.unlink(tmp_file.name)
                
                await asyncio.sleep(0.1)
            
            await room.disconnect()
            
        except Exception as e:
            logger.error(f"Error in listen_for_user_audio: {e}")
    
    async def _process_audio_stream(self, audio_stream: rtc.AudioStream, audio_buffer: list, room_name: str):
        """Process audio frames from stream"""
        try:
            async for frame_event in audio_stream:
                if room_name not in self.active_calls:
                    break
                
                frame = frame_event.frame
                # Convert frame data to numpy array
                audio_data = np.frombuffer(frame.data, dtype=np.int16)
                audio_buffer.append(audio_data)
                
        except Exception as e:
            logger.error(f"Error processing audio stream: {e}")