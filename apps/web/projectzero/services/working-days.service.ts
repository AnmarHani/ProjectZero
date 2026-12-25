// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

/** A day off for the whole organization. `on` is a day such as "2027-03-30". */
export type THoliday = { on: string; name: { en: string; ar: string } };

/** Days are counted as the server counts them: 0 is Monday and 6 is Sunday. */
export type TWorkingDays = {
  week_starts: number;
  working_days: number[];
  holidays: THoliday[];
  /** Whether somebody has saved them. Until then they are the days the organization started with. */
  confirmed: boolean;
};

/** A department's: its own, or the organization's while `own` is false. */
export type TDepartmentWorkingDays = Omit<TWorkingDays, "confirmed"> & { own: boolean };

class WorkingDaysService extends PzApiService {
  load = () => this.call<TWorkingDays>("get", "/settings/working-days/");
  change = (values: Omit<TWorkingDays, "confirmed">) =>
    this.call<TWorkingDays>("put", "/settings/working-days/", values);
  department = (id: string) => this.call<TDepartmentWorkingDays>("get", `/departments/${id}/working-days/`);
  changeDepartment = (id: string, values: Omit<TDepartmentWorkingDays, "week_starts">) =>
    this.call<TDepartmentWorkingDays>("put", `/departments/${id}/working-days/`, values);
}

export const workingDaysService = new WorkingDaysService();
