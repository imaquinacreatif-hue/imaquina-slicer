"""Public FlashForge FNET3 ABI; pinned upstream c45cc8216c184574c36873314ae7caea67c7a1ad. No vendor binary redistributed."""
import ctypes as C
class fnet_log_settings(C.Structure):
 _pack_=8
 _fields_=[('fileDir', C.c_char_p), ('expireHours', C.c_int), ('level', C.c_int)]
class fnet_token_data(C.Structure):
 _pack_=8
 _fields_=[('expiresIn', C.c_int), ('accessToken', C.c_char_p), ('refreshToken', C.c_char_p)]
class fnet_user_profile(C.Structure):
 _pack_=8
 _fields_=[('uid', C.c_char_p), ('nickname', C.c_char_p), ('headImgUrl', C.c_char_p), ('email', C.c_char_p)]
class fnet_update_info(C.Structure):
 _pack_=8
 _fields_=[('status', C.c_char_p), ('title', C.c_char_p), ('content', C.c_char_p), ('tips', C.c_char_p)]
class fnet_wan_dev_info(C.Structure):
 _pack_=8
 _fields_=[('devId', C.c_char_p), ('name', C.c_char_p), ('model', C.c_char_p), ('imageUrl', C.c_char_p), ('status', C.c_char_p), ('location', C.c_char_p), ('serialNumber', C.c_char_p), ('devTopic', C.c_char_p), ('updateInfo', fnet_update_info)]
class fnet_dev_product(C.Structure):
 _pack_=8
 _fields_=[('nozzleTempCtrlState', C.c_int), ('chamberTempCtrlState', C.c_int), ('platformTempCtrlState', C.c_int), ('lightCtrlState', C.c_int), ('internalFanCtrlState', C.c_int), ('externalFanCtrlState', C.c_int)]
class fnet_matl_slot_info(C.Structure):
 _pack_=8
 _fields_=[('slotId', C.c_int), ('hasFilament', C.c_int), ('materialName', C.c_char_p), ('materialColor', C.c_char_p)]
class fnet_matl_station_info(C.Structure):
 _pack_=8
 _fields_=[('slotCnt', C.c_int), ('currentSlot', C.c_int), ('currentLoadSlot', C.c_int), ('stateAction', C.c_int), ('stateStep', C.c_int), ('slotInfos', C.POINTER(fnet_matl_slot_info))]
class fnet_indep_matl_info(C.Structure):
 _pack_=8
 _fields_=[('stateAction', C.c_int), ('stateStep', C.c_int), ('materialName', C.c_char_p), ('materialColor', C.c_char_p)]
class fnet_dev_detail(C.Structure):
 _pack_=8
 _fields_=[('devId', C.c_char_p), ('pid', C.c_int), ('nozzleCnt', C.c_int), ('nozzleStyle', C.c_int), ('measure', C.c_char_p), ('nozzleModel', C.c_char_p), ('firmwareVersion', C.c_char_p), ('macAddr', C.c_char_p), ('ipAddr', C.c_char_p), ('name', C.c_char_p), ('lidar', C.c_int), ('camera', C.c_int), ('moveCtrl', C.c_int), ('extrudeCtrl', C.c_int), ('location', C.c_char_p), ('status', C.c_char_p), ('coordinate', C.c_double * 3), ('jobId', C.c_char_p), ('printFileName', C.c_char_p), ('printFileThumbUrl', C.c_char_p), ('printLayer', C.c_int), ('targetPrintLayer', C.c_int), ('printProgress', C.c_double), ('rightTemp', C.c_double), ('rightTargetTemp', C.c_double), ('leftTemp', C.c_double), ('leftTargetTemp', C.c_double), ('nozzleTemps', C.POINTER(C.c_double)), ('nozzleTargetTemps', C.POINTER(C.c_double)), ('platTemp', C.c_double), ('platTargetTemp', C.c_double), ('chamberTemp', C.c_double), ('chamberTargetTemp', C.c_double), ('fillAmount', C.c_double), ('zAxisCompensation', C.c_double), ('rightFilamentType', C.c_char_p), ('leftFilamentType', C.c_char_p), ('currentPrintSpeed', C.c_double), ('printSpeedAdjust', C.c_double), ('printDuration', C.c_double), ('estimatedTime', C.c_double), ('estimatedRightLen', C.c_double), ('estimatedLeftLen', C.c_double), ('estimatedRightWeight', C.c_double), ('estimatedLeftWeight', C.c_double), ('coolingFanSpeed', C.c_double), ('coolingFanLeftSpeed', C.c_double), ('chamberFanSpeed', C.c_double), ('hasRightFilament', C.c_int), ('hasLeftFilament', C.c_int), ('hasMatlStation', C.c_int), ('matlStationInfo', fnet_matl_station_info), ('indepMatlInfo', fnet_indep_matl_info), ('internalFanStatus', C.c_char_p), ('externalFanStatus', C.c_char_p), ('clearFanStatus', C.c_char_p), ('doorStatus', C.c_char_p), ('lightStatus', C.c_char_p), ('autoShutdown', C.c_char_p), ('autoShutdownTime', C.c_double), ('tvoc', C.c_double), ('remainingDiskSpace', C.c_double), ('cumulativePrintTime', C.c_double), ('cumulativeFilament', C.c_double), ('cameraStreamUrl', C.c_char_p), ('polarRegisterCode', C.c_char_p), ('flashRegisterCode', C.c_char_p), ('errorCode', C.c_char_p)]
class fnet_gcode_tool_data(C.Structure):
 _pack_=8
 _fields_=[('toolId', C.c_int), ('slotId', C.c_int), ('materialName', C.c_char_p), ('materialColor', C.c_char_p), ('filemanetWeight', C.c_double)]
class fnet_gcode_data(C.Structure):
 _pack_=8
 _fields_=[('fileName', C.c_char_p), ('thumbUrl', C.c_char_p), ('printingTime', C.c_double), ('totalFilamentWeight', C.c_double), ('useMatlStation', C.c_int), ('gcodeToolCnt', C.c_int), ('gcodeToolDatas', C.POINTER(fnet_gcode_tool_data))]
