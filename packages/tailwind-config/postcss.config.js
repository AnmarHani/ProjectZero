// ORGDESK-PATCH(W8) begin
import tailwindcss from "@tailwindcss/postcss";
import logicalProperties from "./orgdesk/logical-properties.js";

export default {
  plugins: [tailwindcss(), logicalProperties()],
};
// ORGDESK-PATCH(W8) end
