Global Integer Tour(29)

Function main
	Integer k
	Motor On
	Power High
	Tool 1
	Accel 100, 100 '%
	Speed 100 '%
	Call InitTour
	Pallet 1, Origin, PointX, PointY, 6, 5
	Off DO_09
	Home
	For k = 1 To 29
		Call MoverHuevo(Tour((k - 1) Mod 30), Tour(k Mod 30))             'huevo A
		Call MoverHuevo(Tour((k + 14) Mod 30), Tour((k + 15) Mod 30))     'huevo B
	Next
	Home
Fend
Function MoverHuevo(desde As Integer, hasta As Integer)
	Print "desde=", desde, " hasta=", hasta, " X=", CX(Pallet(1, hasta)), " Y=", CY(Pallet(1, hasta)), " Z=", CZ(Pallet(1, hasta)), " U=", CU(Pallet(1, hasta))
	Jump Pallet(1, desde)
	On DO_09
	Wait 0.5
	Jump Pallet(1, hasta)
	Off DO_09
	Wait 0.5
Fend
Function InitTour
	'Numero de celda del pallet (1..30) en orden de recorrido
	Tour(0) = 1
	Tour(1) = 14
	Tour(2) = 25
	Tour(3) = 21
	Tour(4) = 29
	Tour(5) = 18
	Tour(6) = 5
	Tour(7) = 16
	Tour(8) = 27
	Tour(9) = 19
	Tour(10) = 8
	Tour(11) = 4
	Tour(12) = 12
	Tour(13) = 23
	Tour(14) = 10
	Tour(15) = 6
	Tour(16) = 17
	Tour(17) = 30
	Tour(18) = 22
	Tour(19) = 26
	Tour(20) = 13
	Tour(21) = 2
	Tour(22) = 15
	Tour(23) = 28
	Tour(24) = 24
	Tour(25) = 11
	Tour(26) = 3
	Tour(27) = 7
	Tour(28) = 20
	Tour(29) = 9
Fend

