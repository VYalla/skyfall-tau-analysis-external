/**************************************************************************/
/* mcd.h is a header file to be included in C or C++ programs which need  */
/* to use fortran routines CALL_MCD of MCD.F90                   */
/* implemented from an original include file kindly distributed by:       */
/* (C) John Underwood, Vorticity Ltd. 2005                                */
/* May be freely distributed.                                             */
/**************************************************************************/
/* Modified by Ehouarn Millour (May 2006), for C language compatibility   */
/* adapted to MCD v4.2 "call_mcd" software, E. Millour 01/2007            */
/* adapted to MCD v5.0 "call_mcd" software, E. Millour 10/2012            */
/* adapted to MCD v6.1 "call_mcd" software, T. Pierron 06/2022            */
/**************************************************************************/

#ifndef MCD_H
#define MCD_H

#ifdef __cplusplus
extern "C" {
#endif
    void __mcd_MOD_call_mcd(int *zkey, float *xz, float *xlon, float *xlat,
            int *hireskey, int *datekey, double *xdate, float *localtime,
            const char *dset, int *dust, int *perturkey, float *seedin,
            float *gwlength, int extvarkeys[/*100*/],
            float *pres, float *dens, float *temp,
	    float *zonwind, float *merwind,
            float meanvar[/*5*/],
            float extvar[/*100*/],
            float *seedout,
	    int *ier,
	    int dsetlen);
    void __mcd_MOD_julian(int *month, int *day, int *year,
                 int *hour, int *minute, int *second,
		 int *ierr, double *xdate);
#ifdef __cplusplus
}
#endif

#endif /* of ifndef MCD_H */
