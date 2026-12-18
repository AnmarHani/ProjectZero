// SPDX-License-Identifier: AGPL-3.0-only

import type { NextFunction, Request, Response } from "express";
import express from "express";
import { Controller, Middleware, Post } from "@plane/decorators";
import { logger } from "@plane/logger";
import { requireSecretKey } from "@/lib/auth-middleware";
import { AppError } from "@/lib/errors";
import { LIMITS, ModelProblem, readReport } from "./model";
import { RenderTimeout, renderReport } from "./render";

/** The API sends the model with this type, so that the server's general JSON reader, limited to 100 kB, leaves it. */
export const REPORT_TYPE = "application/vnd.orgdesk.report+json";

const parse = express.json({ type: REPORT_TYPE, limit: LIMITS.bytes });

/** Reads a model of up to 2 MB, and answers 413 or 400 itself rather than through Express's page of errors. */
const readBody = (req: Request, res: Response, next: NextFunction) =>
  parse(req, res, (error?: unknown) => {
    if (!error) return next();
    const status = (error as { status?: number }).status;
    if (status === 413) return res.status(413).json({ code: "too_large", problem: "the body is over 2 MB" });
    return res.status(400).json({ code: "invalid_model", problem: "the body is not JSON" });
  });

/**
 * `POST /live/od/pdf-render`: a report model in, its PDF out (design 11.17). Only the API calls it, with the live
 * server's shared secret. It reads no data and decides no access: every word comes in the model.
 */
@Controller("/od")
export class OrgDeskPdfController {
  @Post("/pdf-render")
  @Middleware(requireSecretKey)
  @Middleware(readBody)
  async render(req: Request, res: Response) {
    let report;
    try {
      report = readReport(req.body);
    } catch (error) {
      if (!(error instanceof ModelProblem)) throw error;
      return res.status(error.code === "too_large" ? 413 : 422).json({ code: error.code, problem: error.problem });
    }
    try {
      const pdf = await renderReport(report);
      res.setHeader("Content-Type", "application/pdf");
      res.setHeader("Content-Length", pdf.length);
      res.setHeader("Cache-Control", "no-store");
      return res.send(pdf);
    } catch (error) {
      const late = error instanceof RenderTimeout;
      logger.error(
        "ORGDESK_PDF: rendering failed",
        new AppError(error, { context: { operation: "pdf-render", late } })
      );
      return res.status(late ? 503 : 500).json({ code: late ? "too_slow" : "render_failed" });
    }
  }
}
