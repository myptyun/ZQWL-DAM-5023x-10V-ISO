#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZQWL-DAM-5023x-10V-ISO RS485 转 0-10V 模拟量模块
(设备实际上报型号: DAM-5803D-10V-ISO)
通过 COM6 + Modbus RTU 设定模拟量输出(AO)

寄存器表(说明书 16 位无符号整型 AO 寄存器地址表):
    第 N 路 AO 寄存器地址 = 0x0050 + (N-1)
    0x0050 第 1 路, 0x0051 第 2 路, ... 0x005D 第 14 路 ...
数据格式: 16 位无符号
    电压型: 1 单位 = 1mV   (例: 0x0C8C=3212 -> 3.212V)
    电流型: 1 单位 = 1uA   (例: 0x15F8=5624 -> 5.624mA)

用法:
    pip install pyserial
    python modbus_ao_com6.py                    # 演示: 第 1 路输出 3.212V
    python modbus_ao_com6.py 1 3.212 2 5.624    # 第 1 路 3.212V, 第 2 路 5.624V
"""
import struct, sys, time
import serial

# ---------------- 通信参数(按模块实际配置修改) ----------------
PORT  = "COM6"
BAUD  = 9600          # 常见 9600 或 115200, 以模块设置为准
PARITY = "N"          # N 无校验
BYTES  = 8
STOP   = 1
SLAVE  = 1            # Modbus 从机地址, 默认 1, 以模块设置为准
AO_BASE = 0x0050      # 第 1 路 AO 寄存器地址

def crc16(data: bytes) -> bytes:
    """Modbus RTU CRC16, 低字节在前"""
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return struct.pack("<H", crc)

def frame_write_one(slave, addr, value):
    """功能码 0x06 写单个寄存器"""
    body = struct.pack(">BBHH", slave, 0x06, addr, value)
    return body + crc16(body)

def frame_write_multi(slave, addr, values):
    """功能码 0x10 写多个寄存器(从 addr 起连续)"""
    n = len(values)
    body = struct.pack(">BBHHB", slave, 0x10, addr, n, n * 2)
    body += b"".join(struct.pack(">H", v) for v in values)
    return body + crc16(body)

def to_reg(volts: float) -> int:
    """电压 V(或电流 mA/1000) -> 寄存器值, 1 单位 = 1mV / 1uA"""
    return int(round(volts * 1000))

def tx(ser: serial.Serial, f: bytes):
    ser.reset_input_buffer()
    ser.write(f)
    time.sleep(0.3)                      # 9600 波特率下留足应答时间
    return ser.read(ser.in_waiting)

def main():
    a = sys.argv[1:]
    if not a:
        a = ["1", "3.212"]               # 默认演示: 第 1 路 3.212V
    regs = {}
    for i in range(0, len(a), 2):
        ch = int(a[i]); volts = float(a[i + 1])
        regs[ch] = to_reg(volts)

    ser = serial.Serial(PORT, BAUD, parity=PARITY, bytesize=BYTES,
                        stopbits=STOP, timeout=1)
    try:
        for ch, val in sorted(regs.items()):
            addr = AO_BASE + ch - 1
            f = frame_write_one(SLAVE, addr, val)
            print("CH%-2d 地址=0x%04X  值=0x%04X (%d)  发送: %s"
                  % (ch, addr, val, val, f.hex(" ")))
            r = tx(ser, f)
            ok = r == f                  # 0x06 成功应答 = 原帧回显
            print("         应答: %-28s %s" % (r.hex(" ") or "(无应答)",
                                               "OK" if ok else "FAIL"))
    finally:
        ser.close()

if __name__ == "__main__":
    main()
