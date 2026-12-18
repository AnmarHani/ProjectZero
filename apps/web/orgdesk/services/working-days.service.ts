// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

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

class WorkingDaysService extends OdApiService {
  load = () => this.call<TWorkingDays>("get", "/settings/working-days/");
  change = (values: Omit<TWorkingDays, "confirmed">) =>
    this.call<TWorkingDays>("put", "/settings/working-days/", values);
}

export const workingDaysService = new WorkingDaysService();
