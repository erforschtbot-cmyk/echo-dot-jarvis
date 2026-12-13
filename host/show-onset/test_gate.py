from receiver import Gate, V
g=Gate()
assert g.update("quiet",0) is None
g.update("watch",1)
assert g.update("speech",2)==V.VOICE_ASSISTANT_STT_VAD_START
assert g.update("speech",3) is None
g.update("watch",4);g.update("idle",5)
assert g.update("quiet",9) is None
g.update("watch",10)
assert g.update("quiet",15)==V.VOICE_ASSISTANT_RUN_END
g.update("watch",16)
assert g.update("quiet",23) is None
print("Gate OK")
