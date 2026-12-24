const GITHUB_REPO = "haithem-feb/haithem-agents";
const BARIDIMOB_RIP = "00799999002910315844";

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, X-Agent-Secret",
};

function getGoogleSecret(env) {
  return String(env.GOOGLE_SECRET || "").trim();
}

function getPcSecret(env) {
  return String(env.PC_SECRET || "").trim();
}

function getPhoneSecret(env) {
  return String(env.PHONE_SECRET || "").trim();
}

function getTikTokSecret(env) {
  return String(env.TIKTOK_WEBHOOK_SECRET || env.PHONE_SECRET || "").trim();
}

function calculatePriceDa(pages) {
  const n = Math.max(1, Number(pages) || 10);
  if (n <= 10) return 1000;
  return 1000 + Math.ceil((n - 10) / 5) * 200;
}

function isValidHttpsUrl(value) {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = "";
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

function decodeBase64Utf8(b64) {
  const clean = String(b64 || "").replace(/\s+/g, "");
  const binary = atob(clean);
  const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
  return new TextDecoder("utf-8").decode(bytes);
}

function detectImageMime(bytes, headerMime) {
  if (headerMime && headerMime.startsWith("image/")) return headerMime;
  if (bytes.length >= 4 && bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) {
    return "image/png";
  }
  if (bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) {
    return "image/jpeg";
  }
  return "";
}

function ghHeaders(token) {
  return {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${token}`,
    "User-Agent": "haithem-agent",
    "Content-Type": "application/json",
  };
}

const TOOLS = [
  {
    functionDeclarations: [
      {
        name: "web_search",
        description: "البحث الحي في الإنترنت لجلب أحدث الأخبار، الأسعار، المعلومات، والروابط من محرك البحث.",
        parameters: { type: "OBJECT", properties: { query: { type: "STRING", description: "عبارة البحث المطلوبة في الإنترنت" } }, required: ["query"] },
      },
      {
        name: "search_drive",
        description: "البحث عن ملفات في Google Drive وإرجاع أسمائها وروابطها.",
        parameters: { type: "OBJECT", properties: { query: { type: "STRING", description: "اسم الملف أو كلمة البحث" } }, required: ["query"] },
      },
      {
        name: "search_gmail",
        description: "البحث في رسائل Gmail ومعرفة العدد الإجمالي للرسائل غير المقروءة.",
        parameters: { type: "OBJECT", properties: { query: { type: "STRING", description: "عبارة البحث مثل is:unread أو اسم المرسل" } }, required: ["query"] },
      },
      {
        name: "send_email",
        description: "إرسال بريد إلكتروني جديد عبر Gmail.",
        parameters: {
          type: "OBJECT",
          properties: {
            to: { type: "STRING", description: "البريد الإلكتروني للمستلم" },
            subject: { type: "STRING", description: "عنوان الرسالة" },
            body: { type: "STRING", description: "نص الرسالة" },
          },
          required: ["to", "subject", "body"],
        },
      },
      {
        name: "get_calendar_events",
        description: "قراءة مواعيد Google Calendar القادمة.",
        parameters: { type: "OBJECT", properties: { days: { type: "NUMBER", description: "عدد الأيام القادمة للبحث فيها (الافتراضي 7)" } } },
      },
      {
        name: "add_calendar_event",
        description: "إضافة موعد جديد إلى Google Calendar.",
        parameters: {
          type: "OBJECT",
          properties: {
            title: { type: "STRING", description: "عنوان الموعد" },
            start_time: { type: "STRING", description: "وقت البداية بصيغة ISO" },
            end_time: { type: "STRING", description: "وقت النهاية بصيغة ISO (اختياري)" },
          },
          required: ["title", "start_time"],
        },
      },
      { name: "check_pc_status", description: "التحقق مما إذا كان حاسوب المستخدم الويندوز مشتعلاً ومتصلاً بالإنترنت حالياً أم منطفئاً." },
      {
        name: "see_pc_screen",
        description: "التقاط لقطة شاشة حية من حاسوب المستخدم الويندوز وإرسالها إلى تيليغرام وتحليل محتواها بصرياً باستخدام Gemini Vision.",
        parameters: { type: "OBJECT", properties: { question: { type: "STRING", description: "ما الذي يريد المستخدم فحصه في شاشة الحاسوب" } } },
      },
      {
        name: "run_pc_shell",
        description: "تنفيذ أمر CMD/Windows على حاسوب المستخدم المحلي.",
        parameters: { type: "OBJECT", properties: { command: { type: "STRING", description: "أمر CMD/Windows صالح" } }, required: ["command"] },
      },
      {
        name: "run_pc_browser",
        description: "فتح صفحة ويب على حاسوب المستخدم عبر Playwright.",
        parameters: {
          type: "OBJECT",
          properties: {
            url: { type: "STRING", description: "الرابط الكامل يبدأ بـ https://" },
            action: { type: "STRING", description: "إما read أو open" },
          },
          required: ["url"],
        },
      },
      {
        name: "set_pc_url",
        description: "حفظ أو تحديث رابط نفق Cloudflare Tunnel الخاص بحاسوب المستخدم.",
        parameters: { type: "OBJECT", properties: { url: { type: "STRING", description: "رابط يبدأ بـ https://" } }, required: ["url"] },
      },
      {
        name: "trigger_phone_action",
        description: "إرسال أمر إلى هاتف المستخدم (Poco F7) عبر MacroDroid Webhook.",
        parameters: {
          type: "OBJECT",
          properties: {
            cmd: { type: "STRING", description: "screen أو open أو url أو file" },
            app: { type: "STRING" },
            link: { type: "STRING" },
            name: { type: "STRING" },
            question: { type: "STRING" },
          },
          required: ["cmd"],
        },
      },
      {
        name: "set_phone_webhook",
        description: "حفظ رابط MacroDroid Webhook الخاص بهاتف المستخدم (Poco F7).",
        parameters: { type: "OBJECT", properties: { url: { type: "STRING" } }, required: ["url"] },
      },
      {
        name: "build_app",
        description: "تشغيل مجلس نماذج الذكاء الاصطناعي المتوازي (build.yml) على GitHub Actions.",
        parameters: {
          type: "OBJECT",
          properties: { prompt: { type: "STRING" }, mode: { type: "STRING" } },
          required: ["prompt"],
        },
      },
      {
        name: "produce_pptx_tiktok",
        description: "تشغيل مصنع عروض PowerPoint وفيديوهات TikTok (tiktok_pptx_factory.yml) على GitHub Actions.",
        parameters: {
          type: "OBJECT",
          properties: {
            mode: { type: "STRING", enum: ["produce", "report", "add_order"] },
            topic: { type: "STRING" },
            lang: { type: "STRING" },
            pages: { type: "STRING" },
            style: { type: "STRING" },
            outline: { type: "STRING" },
            client: { type: "STRING" },
            paid: { type: "STRING" },
            template: { type: "STRING" },
            order_id: { type: "STRING" },
          },
        },
      },
      {
        name: "create_test_tiktok_order",
        description: "إنشاء طلب عميل تجريبي وحفظه في الذاكرة بحالة awaiting_payment.",
        parameters: {
          type: "OBJECT",
          properties: {
            client_handle: { type: "STRING" },
            topic: { type: "STRING" },
            lang: { type: "STRING" },
            pages_hint: { type: "NUMBER" },
            notes: { type: "STRING" },
          },
          required: ["topic"],
        },
      },
      {
        name: "get_tiktok_order",
        description: "قراءة تفاصيل طلب عميل من الذاكرة.",
        parameters: { type: "OBJECT", properties: { order_id: { type: "STRING" } } },
      },
      {
        name: "confirm_tiktok_order_payment",
        description: "تأكيد استلام الدفع لطلب عميل وتشغيل مصنع PPTX على GitHub Actions.",
        parameters: { type: "OBJECT", properties: { order_id: { type: "STRING" } } },
      },
      {
        name: "deliver_tiktok_order",
        description: "تسجيل رابط Google Drive لطلب عميل وتحديث حالته إلى delivered.",
        parameters: {
          type: "OBJECT",
          properties: { order_id: { type: "STRING" }, drive_url: { type: "STRING" } },
          required: ["order_id", "drive_url"],
        },
      },
      {
        name: "run_autonomous_team",
        description: "تشغيل أو استئناف أو اعتماد الفريق التنفيذي المستقل (team.yml).",
        parameters: {
          type: "OBJECT",
          properties: {
            action: { type: "STRING", enum: ["start", "resume", "approve", "status"] },
            goal: { type: "STRING" },
            project_slug: { type: "STRING" },
            user_reply: { type: "STRING" },
            max_steps: { type: "STRING" },
          },
          required: ["action"],
        },
      },
      { name: "get_github_status", description: "قراءة الحالة الحقيقية لآخر تشغيلات GitHub Actions ومحتوى team_state.json.", parameters: { type: "OBJECT", properties: {} } },
      { name: "read_project_file", description: "قراءة محتوى ملف داخل مجلد projects/ في مستودع GitHub.", parameters: { type: "OBJECT", properties: { path: { type: "STRING" } } } },
      { name: "ask_groq", description: "توجيه سؤال إلى Groq فقط عندما يطلب المستخدم ذلك صراحةً.", parameters: { type: "OBJECT", properties: { prompt: { type: "STRING" } }, required: ["prompt"] } },
      { name: "clear_memory", description: "مسح ذاكرة المحادثة الحالية والبدء من جديد." },
    ],
  },
];

export default {
  async fetch(request, env, ctx) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    if (request.method !== "POST") {
      return new Response("Haithem Agent is running!", { status: 200, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const urlPath = url.pathname;

    if (urlPath === "/web-order") {
      try {
        const body = await request.json();
        const result = await handleWebOrderIntake(body, env, ctx);
        return new Response(JSON.stringify(result), {
          status: result.ok ? 200 : 400,
          headers: { "Content-Type": "application/json", ...CORS_HEADERS },
        });
      } catch (err) {
        return new Response(JSON.stringify({ ok: false, error: err.message }), {
          status: 400,
          headers: { "Content-Type": "application/json", ...CORS_HEADERS },
        });
      }
    }

    if (urlPath === "/tiktok-order") {
      const secret = getTikTokSecret(env);
      const provided = (request.headers.get("X-Agent-Secret") || "").trim();
      if (!secret || provided !== secret) return new Response("Forbidden", { status: 403 });
      try {
        const body = await request.json();
        const result = await handleTikTokOrderIntake(body, env, ctx);
        return new Response(JSON.stringify(result), { status: 200, headers: { "Content-Type": "application/json" } });
      } catch (err) {
        return new Response(JSON.stringify({ ok: false, error: err.message }), { status: 400, headers: { "Content-Type": "application/json" } });
      }
    }

    if (urlPath === "/deliver-order") {
      const secret = getTikTokSecret(env);
      const provided = (request.headers.get("X-Agent-Secret") || "").trim();
      if (!secret || provided !== secret) return new Response("Forbidden", { status: 403 });
      try {
        const body = await request.json();
        const result = await handleOrderDelivery(body, env, ctx);
        return new Response(JSON.stringify(result), { status: result.ok ? 200 : 404, headers: { "Content-Type": "application/json" } });
      } catch (err) {
        return new Response(JSON.stringify({ ok: false, error: err.message }), { status: 400, headers: { "Content-Type": "application/json" } });
      }
    }

    if (urlPath === "/register-pc") {
      try {
        const data = await request.json();
        const pcSecret = getPcSecret(env);
        const cleanUrl = String(data.url || "").trim().replace(/\/$/, "");
        if (!pcSecret || data.secret !== pcSecret || !isValidHttpsUrl(cleanUrl)) {
          return new Response("Forbidden", { status: 403 });
        }
        const prevUrl = await env.MEMORY.get("pc_tunnel_url");
        await env.MEMORY.put("pc_tunnel_url", cleanUrl);

        const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
        if (allowedChatId && env.TELEGRAM_TOKEN && cleanUrl !== prevUrl) {
          const nowAlgeria = new Date().toLocaleString("en-CA", { timeZone: "Africa/Algiers", hour12: false });
          ctx.waitUntil(
            sendTelegram(
              env.TELEGRAM_TOKEN,
              allowedChatId,
              `🟢 حاسوبك اشتغل واتصل الآن بالبوت (${nowAlgeria})\nجاهز لاستقبال الأوامر وتصوير الشاشة!`
            ).catch(() => {})
          );
        }
        return new Response("Registered", { status: 200 });
      } catch {
        return new Response("Bad Request", { status: 400 });
      }
    }

    if (urlPath === "/phone-report") {
      const phoneSecret = getPhoneSecret(env);
      const providedSecret = (request.headers.get("X-Agent-Secret") || "").trim();
      if (!phoneSecret || providedSecret !== phoneSecret) return new Response("Forbidden", { status: 403 });
      const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
      if (!allowedChatId) return new Response("ALLOWED_CHAT_ID is not configured", { status: 400 });
      const headerMime = (request.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      const buffer = await request.arrayBuffer();
      if (buffer.byteLength === 0) return new Response("Empty Body", { status: 400 });
      if (buffer.byteLength > 8 * 1024 * 1024) return new Response("Payload Too Large", { status: 413 });
      ctx.waitUntil(handlePhoneReport(buffer, headerMime, allowedChatId, env));
      return new Response("Received", { status: 200 });
    }

    if (urlPath === "/phone-file") {
      const phoneSecret = getPhoneSecret(env);
      const providedSecret = (request.headers.get("X-Agent-Secret") || "").trim();
      if (!phoneSecret || providedSecret !== phoneSecret) return new Response("Forbidden", { status: 403 });
      const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
      if (!allowedChatId) return new Response("ALLOWED_CHAT_ID is not configured", { status: 400 });
      const headerMime = (request.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      const buffer = await request.arrayBuffer();
      if (buffer.byteLength === 0) {
        ctx.waitUntil(sendTelegram(env.TELEGRAM_TOKEN, allowedChatId, "❌ لم يُعثر على الملف أو أن حجمه فارغ داخل مجلد `Download/bot_share`.").catch(() => {}));
        return new Response("Empty Body", { status: 400 });
      }
      if (buffer.byteLength > 20 * 1024 * 1024) {
        ctx.waitUntil(sendTelegram(env.TELEGRAM_TOKEN, allowedChatId, "❌ حجم الملف كبير جداً للإرسال عبر البوت.").catch(() => {}));
        return new Response("Payload Too Large", { status: 413 });
      }
      const queryName = (url.searchParams.get("name") || "").trim();
      ctx.waitUntil(handlePhoneFile(buffer, headerMime, queryName, allowedChatId, env));
      return new Response("Received", { status: 200 });
    }

    let update;
    try {
      update = await request.json();
    } catch {
      return new Response("Bad Request", { status: 400 });
    }

    if (update.callback_query) {
      ctx.waitUntil(handleTelegramCallback(update.callback_query, env));
      return new Response("OK", { status: 200 });
    }

    const message = update.message;
    if (!message || (!message.text && !message.photo && !message.voice)) {
      return new Response("OK", { status: 200 });
    }

    ctx.waitUntil(handleMessage(message, env));
    return new Response("OK", { status: 200 });
  },
};

async function handleWebOrderIntake(payload, env, ctx) {
  const topic = String(payload.topic || "").trim();
  const email = String(payload.email || "").trim();
  const receiptBase64 = String(payload.receipt_base64 || "").trim();
  const receiptMime = String(payload.receipt_mime || "image/jpeg").trim();

  if (!topic || !email || !receiptBase64) {
    return { ok: false, error: "الموضوع والبريد الإلكتروني وصورة الوصل مطلوبة." };
  }

  const language = String(payload.language || "Arabic").trim();
  const pages = Math.min(30, Math.max(5, Number(payload.pages) || 10));
  const style = String(payload.style || "Apple Dark Cyan").trim();
  const outline = String(payload.outline || "").trim().slice(0, 1500);
  const contact = String(payload.contact || "").trim();
  const uiLang = String(payload.ui_lang || "ar").trim().toLowerCase();
  const priceDa = calculatePriceDa(pages);
  const orderId = `WEB-${Date.now().toString(36).toUpperCase()}`;

  const orderRecord = {
    order_id: orderId,
    source: "web_portal",
    client_handle: contact || email,
    email,
    contact,
    topic,
    language,
    pages,
    style,
    outline,
    ui_lang: uiLang,
    price_da: priceDa,
    rip: BARIDIMOB_RIP,
    status: "awaiting_payment",
    created_at: new Date().toISOString(),
  };

  await env.MEMORY.put(`tiktok_order:${orderId}`, JSON.stringify(orderRecord));
  await env.MEMORY.put("last_tiktok_order_id", orderId);

  const tasks = [];

  if (env.GOOGLE_SCRIPT_URL && getGoogleSecret(env)) {
    let subject = `تم استلام طلبك (${orderId}) — ProSlides DZ`;
    let body =
      `مرحباً،\n\n` +
      `تم استلام طلبك لتصميم عرض PowerPoint بنجاح وهو الآن قيد مراجعة وصل الدفع.\n` +
      `• رقم الطلب: ${orderId}\n` +
      `• الموضوع: ${topic}\n` +
      `• اللغة: ${language} | الشرائح: ${pages} | الستايل: ${style}\n` +
      `• السعر: ${priceDa} دج\n\n` +
      `عرضك سيبقى خاصاً 100%، وبمجرد تأكيد الدفع سيبدأ النظام تلقائياً بتصميمه وإرسال رابط Google Drive إلى هذا البريد.\n\nProSlides DZ`;

    if (uiLang === "fr") {
      subject = `Commande reçue (${orderId}) — ProSlides DZ`;
      body =
        `Bonjour,\n\n` +
        `Votre commande PowerPoint a bien été reçue et est en attente de vérification du reçu BaridiMob.\n` +
        `• Commande : ${orderId}\n• Sujet : ${topic}\n• Langue : ${language} | Slides : ${pages} | Style : ${style}\n• Prix : ${priceDa} DA\n\n` +
        `Votre présentation reste 100% confidentielle. Dès confirmation, vous recevrez le lien Google Drive par email.\n\nProSlides DZ`;
    } else if (uiLang === "en") {
      subject = `Order Received (${orderId}) — ProSlides DZ`;
      body =
        `Hello,\n\n` +
        `We have received your PowerPoint order and your BaridiMob receipt is under review.\n` +
        `• Order ID: ${orderId}\n• Topic: ${topic}\n• Language: ${language} | Slides: ${pages} | Style: ${style}\n• Price: ${priceDa} DZA\n\n` +
        `Your deck stays 100% private. Once verified, your Google Drive link will be emailed to you automatically.\n\nProSlides DZ`;
    }

    tasks.push(callGoogleScript(env.GOOGLE_SCRIPT_URL, "send_email", { to: email, subject, body }, env).catch(() => {}));
  }

  const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
  if (allowedChatId && env.TELEGRAM_TOKEN) {
    const caption =
      `🌐 طلب موقع جديد (${orderId})\n` +
      `• الموضوع: ${topic}\n` +
      `• اللغة: ${language} | الشرائح: ${pages}\n` +
      `• الستايل: ${style}\n` +
      `• السعر: ${priceDa} دج\n` +
      `• البريد: ${email}\n` +
      (contact ? `• تواصل: ${contact}\n` : "") +
      (outline ? `• الخطة: ${outline.slice(0, 260)}\n` : "") +
      `\n⏳ بانتظار تأكيدك للدفع لتشغيل المصنع الخاص:`;

    const replyMarkup = {
      inline_keyboard: [
        [
          { text: "✅ تأكيد الدفع وتشغيل المصنع", callback_data: `pay_ok:${orderId}` },
          { text: "❌ رفض الطلب", callback_data: `pay_no:${orderId}` },
        ],
      ],
    };

    tasks.push(sendTelegramPhoto(env.TELEGRAM_TOKEN, allowedChatId, receiptBase64, receiptMime, caption, replyMarkup).catch(() => {}));
  }

  if (ctx?.waitUntil) ctx.waitUntil(Promise.all(tasks));
  else await Promise.all(tasks);

  return { ok: true, order_id: orderId, status: "awaiting_payment", price_da: priceDa };
}

async function handleTelegramCallback(callbackQuery, env) {
  const chatId = callbackQuery?.message?.chat?.id;
  const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
  if (!chatId || (allowedChatId && String(chatId) !== allowedChatId)) return;

  const data = String(callbackQuery.data || "");
  await answerCallbackQuery(env.TELEGRAM_TOKEN, callbackQuery.id, "جاري التنفيذ...").catch(() => {});

  if (data.startsWith("pay_ok:")) {
    const orderId = data.slice("pay_ok:".length).trim().toUpperCase();
    const key = `tiktok_order:${orderId}`;
    const order = await env.MEMORY.get(key, { type: "json" });
    if (!order) {
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ لم يتم العثور على الطلب \`${orderId}\`.`);
      return;
    }
    if (order.status === "paid_processing" || order.status === "delivered") {
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `ℹ️ الطلب \`${orderId}\` تم تأكيده مسبقاً (${order.status}).`);
      return;
    }

    order.status = "paid_processing";
    order.paid_at = new Date().toISOString();
    await env.MEMORY.put(key, JSON.stringify(order));

    const r = await triggerPptxFactory(env, {
      mode: "produce",
      topic: order.topic,
      lang: order.language,
      pages: String(order.pages || 10),
      style: order.style || "",
      outline: order.outline || "",
      client: order.email || order.client_handle,
      paid: "true",
      order_id: orderId,
    });

    if (r.ok) {
      await sendTelegram(
        env.TELEGRAM_TOKEN,
        chatId,
        `✅ تم تأكيد الدفع للطلب \`${orderId}\` (${order.price_da} دج) وانطلق المصنع الخاص على GitHub Actions.\nسيُرفع الملف إلى Google Drive ويُرسل تلقائياً إلى: ${order.email || order.client_handle}`
      );
    } else {
      order.status = "paid_dispatch_failed";
      await env.MEMORY.put(key, JSON.stringify(order));
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ تم تأكيد الدفع لكن فشل تشغيل المصنع: ${r.error}`);
    }
    return;
  }

  if (data.startsWith("pay_no:")) {
    const orderId = data.slice("pay_no:".length).trim().toUpperCase();
    const key = `tiktok_order:${orderId}`;
    const order = await env.MEMORY.get(key, { type: "json" });
    if (order) {
      order.status = "rejected";
      order.rejected_at = new Date().toISOString();
      await env.MEMORY.put(key, JSON.stringify(order));
    }
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ تم رفض الطلب \`${orderId}\` ولم يتم تشغيل المصنع.`);
  }
}

async function transcribeTelegramVoice(token, fileId, groqApiKey) {
  if (!groqApiKey) return "";
  const metaRes = await fetch(`https://api.telegram.org/bot${token}/getFile?file_id=${encodeURIComponent(fileId)}`);
  const meta = await metaRes.json();
  const filePath = meta?.result?.file_path;
  if (!meta?.ok || !filePath) return "";
  const audioRes = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`);
  if (!audioRes.ok) return "";
  const audioBuf = await audioRes.arrayBuffer();
  const form = new FormData();
  form.append("file", new Blob([audioBuf], { type: "audio/ogg" }), "voice.ogg");
  form.append("model", "whisper-large-v3-turbo");
  const trRes = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
    method: "POST",
    headers: { Authorization: `Bearer ${groqApiKey}` },
    body: form,
  });
  if (!trRes.ok) return "";
  const trData = await trRes.json();
  return String(trData?.text || "").trim();
}

async function planTikTokOrder(payload, env) {
  const topic = String(payload.topic || payload.project || "").trim() || "عرض تقديمي احترافي";
  const lang = String(payload.lang || "Arabic").trim();
  const pagesHint = Number(payload.pages_hint || payload.pages || 0);
  let searchSummary = "";
  if (env.TAVILY_API_KEY) {
    try {
      const tav = await callTavily(env.TAVILY_API_KEY, `${topic} presentation outline key points 2026`);
      searchSummary = String(tav?.answer || "").slice(0, 600);
    } catch {}
  }
  let plan = {
    recommended_pages: pagesHint > 0 ? Math.min(30, Math.max(4, pagesHint)) : 10,
    language: lang,
    outline: [
      { slide: 1, title: "المقدمة والأهداف", focus: "تعريف الموضوع وأهميته" },
      { slide: 2, title: "التحليل والبيانات", focus: "أرقام ومؤشرات أساسية" },
      { slide: 3, title: "الحلول والتطبيق", focus: "خطوات عملية ومقارنة" },
      { slide: 4, title: "الخلاصة والتوصيات", focus: "نتائج واضحة ومراجع" },
    ],
    verification_note: "خطة أولية جاهزة للمراجعة.",
  };
  if (env.GEMINI_API_KEY) {
    try {
      const ai = await postGeminiWithFallback(env.GEMINI_API_KEY, {
        contents: [{
          role: "user",
          parts: [{
            text: `أنت مخطط عروض تقديمية. حلّل طلب العميل التالي وأرجع JSON فقط:
الموضوع: ${topic} | اللغة: ${lang} | ملاحظات: ${String(payload.notes || "").slice(0, 300)} | الشرائح: ${pagesHint || "غير محدد"} | ملخص: ${searchSummary}
{"recommended_pages": 10, "language": "Arabic", "outline": [{"slide": 1, "title": "...", "focus": "..."}], "verification_note": "..."}`,
          }],
        }],
        generationConfig: { responseMimeType: "application/json" },
      });
      const raw = ai?.candidates?.[0]?.content?.parts?.[0]?.text;
      if (raw) {
        const parsed = JSON.parse(raw);
        const rec = Number(parsed.recommended_pages) || plan.recommended_pages;
        plan = {
          recommended_pages: pagesHint > 0 ? Math.min(30, Math.max(4, pagesHint)) : Math.min(30, Math.max(4, rec)),
          language: String(parsed.language || lang || "Arabic"),
          outline: Array.isArray(parsed.outline) && parsed.outline.length ? parsed.outline.slice(0, 12) : plan.outline,
          verification_note: String(parsed.verification_note || "تم التحقق من الخطة."),
        };
      }
    } catch {}
  }
  return { topic, ...plan };
}

async function handleTikTokOrderIntake(payload, env, ctx) {
  const clientName = String(payload.client_handle || payload.client || payload.client_id || "TikTok Client").trim();
  const orderId = `TTK-${Date.now().toString(36).toUpperCase()}`;
  const planned = await planTikTokOrder(payload, env);
  const priceDa = calculatePriceDa(planned.recommended_pages);
  const clientQuoteMessage =
    `مرحباً ${clientName}، تم إعداد خطة عرضك حول "${planned.topic}" (${planned.recommended_pages} شريحة).\n` +
    `السعر الإجمالي: ${priceDa} دج.\nللدفع عبر BaridiMob، حوّل المبلغ إلى RIP:\n${BARIDIMOB_RIP}\nثم أرسل لقطة الدفع هنا وسنبدأ التنفيذ فور تأكيد الإدارة.`;

  const orderRecord = {
    order_id: orderId,
    source: "tiktok_dm",
    client_handle: clientName,
    topic: planned.topic,
    language: planned.language,
    pages: planned.recommended_pages,
    price_da: priceDa,
    rip: BARIDIMOB_RIP,
    outline: planned.outline,
    verification_note: planned.verification_note,
    status: "awaiting_payment",
    created_at: new Date().toISOString(),
    client_quote_message: clientQuoteMessage,
  };

  await env.MEMORY.put(`tiktok_order:${orderId}`, JSON.stringify(orderRecord));
  await env.MEMORY.put("last_tiktok_order_id", orderId);

  const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
  if (allowedChatId && env.TELEGRAM_TOKEN) {
    const outlineText = planned.outline.slice(0, 6).map((item) => `• شريحة ${item.slide}: ${item.title}`).join("\n");
    const tgText =
      `🧾 *طلب عميل جديد من TikTok* (\`${orderId}\`)\n` +
      `• العميل: ${clientName}\n• الموضوع: ${planned.topic}\n• اللغة: ${planned.language} | الشرائح: ${planned.recommended_pages}\n• التسعير: *${priceDa} دج*\n• الحالة: بانتظار تأكيد الدفع ⏳\n\n*الخطة الأولية:*\n${outlineText}\n\nلتأكيد الدفع وبدء التنفيذ أرسل:\n\`/pay ${orderId}\``;
    const sendPromise = sendTelegram(env.TELEGRAM_TOKEN, allowedChatId, tgText).catch(() => {});
    if (ctx?.waitUntil) ctx.waitUntil(sendPromise);
    else await sendPromise;
  }

  return { ok: true, order_id: orderId, status: "awaiting_payment", pages: planned.recommended_pages, price_da: priceDa, rip: BARIDIMOB_RIP, outline: planned.outline, client_message: clientQuoteMessage };
}

async function handleOrderDelivery(payload, env, ctx) {
  const orderId = String(payload.order_id || (await env.MEMORY.get("last_tiktok_order_id")) || "").trim().toUpperCase();
  const driveUrl = String(payload.drive_url || payload.url || "").trim();
  if (!orderId || !isValidHttpsUrl(driveUrl)) {
    return { ok: false, error: "order_id و drive_url صالح مطلوبان." };
  }
  const key = `tiktok_order:${orderId}`;
  const order = await env.MEMORY.get(key, { type: "json" });
  if (!order) {
    return { ok: false, error: `الطلب ${orderId} غير موجود.` };
  }
  order.status = "delivered";
  order.drive_url = driveUrl;
  order.delivered_at = new Date().toISOString();
  await env.MEMORY.put(key, JSON.stringify(order));

  const tasks = [];
  let emailed = false;

  if (order.email && env.GOOGLE_SCRIPT_URL && getGoogleSecret(env)) {
    const uiLang = String(order.ui_lang || "ar").toLowerCase();
    let subject = `عرضك جاهز للتحميل (${orderId}) — ProSlides DZ`;
    let body =
      `مرحباً،\n\n` +
      `تم إنجاز عرض PowerPoint الخاص بك حول "${order.topic}" (${order.pages} شريحة) بنجاح!\n\n` +
      `رابط التحميل من Google Drive:\n${driveUrl}\n\n` +
      `شكراً لثقتك بنا — ProSlides DZ`;

    if (uiLang === "fr") {
      subject = `Votre présentation est prête (${orderId}) — ProSlides DZ`;
      body = `Bonjour,\n\nVotre présentation PowerPoint "${order.topic}" (${order.pages} slides) est prête !\n\nLien Google Drive :\n${driveUrl}\n\nMerci pour votre confiance — ProSlides DZ`;
    } else if (uiLang === "en") {
      subject = `Your Presentation Is Ready (${orderId}) — ProSlides DZ`;
      body = `Hello,\n\nYour custom PowerPoint deck "${order.topic}" (${order.pages} slides) is ready!\n\nGoogle Drive Download Link:\n${driveUrl}\n\nThank you — ProSlides DZ`;
    }

    emailed = true;
    tasks.push(callGoogleScript(env.GOOGLE_SCRIPT_URL, "send_email", { to: order.email, subject, body }, env).catch(() => {}));
  }

  const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
  if (allowedChatId && env.TELEGRAM_TOKEN) {
    tasks.push(
      sendTelegram(
        env.TELEGRAM_TOKEN,
        allowedChatId,
        `📦 *تم تسليم الطلب* (\`${orderId}\`) ✅\n• العميل: ${order.email || order.client_handle}\n• إرسال Gmail تلقائي: ${emailed ? "نعم ✅" : "لا يوجد إيميل"}\n• الرابط: ${driveUrl}`
      ).catch(() => {})
    );
  }

  if (ctx?.waitUntil) ctx.waitUntil(Promise.all(tasks));
  else await Promise.all(tasks);

  return { ok: true, order_id: orderId, status: "delivered", emailed, drive_url: driveUrl };
}

async function handlePhoneReport(buffer, headerMime, chatId, env) {
  try {
    const bytes = new Uint8Array(buffer);
    const detectedMime = detectImageMime(bytes, headerMime);
    if (detectedMime) {
      const base64 = arrayBufferToBase64(buffer);
      const pendingPrompt = await env.MEMORY.get("phone_pending_prompt");
      if (pendingPrompt) await env.MEMORY.delete("phone_pending_prompt");
      const prompt = pendingPrompt || "هذه لقطة شاشة وصلت للتو من هاتف المستخدم (Poco F7). صِف ما يظهر فيها بدقة واختصار.";
      await sendTelegramPhoto(env.TELEGRAM_TOKEN, chatId, base64, detectedMime, "📱 لقطة شاشة الهاتف (Poco F7)").catch(() => {});
      const analysis = await analyzeImageWithGemini(env.GEMINI_API_KEY, base64, detectedMime, prompt);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `📱 *تحليل شاشة الهاتف:*\n${analysis}`);
      return;
    }
    const rawText = new TextDecoder("utf-8").decode(bytes).trim();
    let displayText = rawText;
    try {
      const parsed = JSON.parse(rawText);
      displayText = parsed.output || parsed.message || JSON.stringify(parsed, null, 2);
    } catch {}
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, `📱 *تقرير من الهاتف (Poco F7):*\n${displayText.slice(0, 3500)}`);
  } catch (error) {
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, `حدث خطأ أثناء معالجة تقرير الهاتف: ${error.message}`);
  }
}

async function handlePhoneFile(buffer, headerMime, queryName, chatId, env) {
  try {
    let fileName = queryName || (await env.MEMORY.get("phone_pending_file")) || "file_from_phone";
    await env.MEMORY.delete("phone_pending_file").catch(() => {});
    const ok = await sendTelegramDocument(env.TELEGRAM_TOKEN, chatId, buffer, headerMime || "application/octet-stream", fileName, `📁 ملف من الهاتف (Poco F7): ${fileName}`);
    if (!ok) await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ تعذر إرسال الملف (${fileName}) عبر تيليغرام.`);
  } catch (error) {
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, `حدث خطأ أثناء إرسال ملف الهاتف: ${error.message}`);
  }
}

async function handleMessage(message, env) {
  const chatId = message.chat.id;
  const allowedChatId = String(env.ALLOWED_CHAT_ID || "").trim();
  if (allowedChatId && String(chatId) !== allowedChatId) return;

  const memoryKey = `chat_${chatId}`;
  try {
    if (message.photo && message.photo.length > 0) {
      const bestPhoto = message.photo[message.photo.length - 1];
      const { base64, mimeType } = await downloadTelegramFile(env.TELEGRAM_TOKEN, bestPhoto.file_id);
      const caption = (message.caption || "").trim();
      const prompt = caption || "حلّل هذه الصورة أو لقطة الشاشة واشرح ما يظهر فيها بوضوح واختصار.";
      const analysis = await analyzeImageWithGemini(env.GEMINI_API_KEY, base64, mimeType, prompt);
      const saved = await env.MEMORY.get(memoryKey, { type: "json" });
      const history = Array.isArray(saved) ? saved : [];
      history.push({ role: "user", parts: [{ text: caption ? `[أرسل صورة]: ${caption}` : "[أرسل لقطة شاشة]" }] });
      history.push({ role: "model", parts: [{ text: analysis }] });
      await env.MEMORY.put(memoryKey, JSON.stringify(history.slice(-20)));
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, analysis);
      return;
    }

    let userText = (message.text || "").trim();
    if (!userText && message.voice?.file_id) {
      userText = await transcribeTelegramVoice(env.TELEGRAM_TOKEN, message.voice.file_id, env.GROQ_API_KEY);
      if (!userText) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, "لم أتمكن من تفريغ الرسالة الصوتية، أعد المحاولة أو أرسل نصاً.");
        return;
      }
    }
    if (!userText) return;

    if (userText === "/myid") {
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `معرّف حسابك (\`ALLOWED_CHAT_ID\`):\n\`${chatId}\``);
      return;
    }
    if (userText === "/clear") {
      await env.MEMORY.delete(memoryKey);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, "تم مسح ذاكرة المحادثة بنجاح.");
      return;
    }
    if (userText.startsWith("/pay")) {
      let orderId = userText.replace(/^\/pay\s*/i, "").trim().toUpperCase();
      if (!orderId) orderId = String((await env.MEMORY.get("last_tiktok_order_id")) || "").trim();
      if (!orderId) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, "أرسل رقم الطلب بعد الأمر، مثال:\n`/pay WEB-XXXX`");
        return;
      }
      const key = `tiktok_order:${orderId}`;
      const order = await env.MEMORY.get(key, { type: "json" });
      if (!order) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ لم يتم العثور على الطلب \`${orderId}\`.`);
        return;
      }
      order.status = "paid_processing";
      order.paid_at = new Date().toISOString();
      await env.MEMORY.put(key, JSON.stringify(order));

      const r = await triggerPptxFactory(env, {
        mode: "produce",
        topic: order.topic,
        lang: order.language,
        pages: String(order.pages || 10),
        style: order.style || "",
        outline: typeof order.outline === "string" ? order.outline : "",
        client: order.email || order.client_handle,
        paid: "true",
        order_id: orderId,
      });
      if (r.ok) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, `✅ تم تأكيد دفع الطلب \`${orderId}\` (${order.price_da} دج) وبدء التنفيذ على GitHub Actions.`);
      } else {
        order.status = "paid_dispatch_failed";
        await env.MEMORY.put(key, JSON.stringify(order));
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ تم تأكيد الدفع لكن فشل تشغيل المصنع: ${r.error}`);
      }
      return;
    }

    if (userText === "/status") {
      const statusData = await getGitHubStatus(env);
      if (!statusData.ok) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ تعذر جلب حالة GitHub: ${statusData.error}`);
        return;
      }
      const ts = statusData.team_state;
      const progressText = ts ? (Array.isArray(ts.tasks) && ts.tasks.length > 0 ? `${ts.current_index || 0}/${ts.tasks.length}` : `${ts.current_index || 0} خطوة`) : "0";
      const teamLine = ts
        ? `🤖 الفريق المستقل:\n- المشروع: ${ts.project_slug || "-"}\n- الحالة: ${ts.status || "-"}\n- التقدم: ${progressText}\n- آخر تحديث: ${ts.updated_at || "-"}`
        : "🤖 الفريق المستقل: لا يوجد ملف team_state.json حالياً.";
      const runsLines = (statusData.latest_runs || [])
        .map((r) => `- #${r.run_number} | ${r.name} | ${r.status}${r.conclusion ? ` (${r.conclusion})` : ""}\n  ${r.url}`)
        .join("\n");
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `${teamLine}\n\n⚙️ آخر تشغيلات GitHub Actions:\n${runsLines || "لا توجد تشغيلات."}`);
      return;
    }

    if (userText.startsWith("/pptx")) {
      const raw = userText.replace(/^\/pptx\s*/i, "").trim();
      const args = raw.toLowerCase() === "report" ? { mode: "report" } : { mode: "produce", topic: raw, pages: "10" };
      const r = await triggerPptxFactory(env, args);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, r.ok ? "🎬 تم إطلاق مصنع PPTX/TikTok على GitHub Actions." : `❌ ${r.error}`);
      return;
    }

    if (userText.startsWith("/team")) {
      const rest = userText.replace(/^\/team\s*/i, "").trim();
      if (!rest) {
        await sendTelegram(env.TELEGRAM_TOKEN, chatId, "استخدام الأمر:\n`/team start <الهدف>`\n`/team resume`\n`/team approve <ردك>`\n`/team status`");
        return;
      }
      let args = { action: "start", goal: rest };
      if (/^resume$/i.test(rest)) args = { action: "resume" };
      else if (/^status$/i.test(rest)) args = { action: "status" };
      else if (/^approve\b/i.test(rest)) args = { action: "approve", user_reply: rest.replace(/^approve\s*/i, "").trim() || "موافق" };
      else if (/^start\s+/i.test(rest)) args = { action: "start", goal: rest.replace(/^start\s+/i, "").trim() };
      const res = await triggerAutonomousTeam(env, args, chatId);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, res.ok ? `🧭 تم إطلاق الفريق المستقل (${res.action}) على GitHub Actions بنجاح.` : `❌ تعذر إطلاق الفريق المستقل: ${res.error}`);
      return;
    }

    if (userText.startsWith("/setpc")) {
      const u = userText.replace(/^\/setpc\s*/i, "").trim().replace(/\/$/, "");
      if (!isValidHttpsUrl(u)) { await sendTelegram(env.TELEGRAM_TOKEN, chatId, "أرسل رابطاً يبدأ بـ https://"); return; }
      await env.MEMORY.put("pc_tunnel_url", u);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `✅ تم حفظ رابط الحاسوب بنجاح:\n${u}`);
      return;
    }
    if (userText.startsWith("/setphone")) {
      const u = userText.replace(/^\/setphone\s*/i, "").trim();
      if (!isValidHttpsUrl(u)) { await sendTelegram(env.TELEGRAM_TOKEN, chatId, "أرسل رابط MacroDroid Webhook يبدأ بـ https://"); return; }
      await env.MEMORY.put("phone_webhook_url", u);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `✅ تم حفظ رابط الهاتف (Poco F7) بنجاح:\n${u}`);
      return;
    }
    if (userText.startsWith("/open")) {
      const app = userText.replace(/^\/open\s*/i, "").trim().toLowerCase();
      const res = await triggerPhoneWebhook({ cmd: "open", app }, env);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, res.message);
      return;
    }
    if (userText.startsWith("/url")) {
      const link = userText.replace(/^\/url\s*/i, "").trim();
      const res = await triggerPhoneWebhook({ cmd: "url", link }, env);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, res.message);
      return;
    }
    if (userText.startsWith("/file")) {
      const name = userText.replace(/^\/file\s*/i, "").trim();
      const res = await triggerPhoneWebhook({ cmd: "file", name }, env);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, res.message);
      return;
    }
    if (userText === "/pcstatus") {
      const status = await pingLocalPC(env);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, status.message);
      return;
    }
    if (userText.startsWith("/screen")) {
      const question = userText.replace(/^\/screen\s*/i, "").trim();
      const res = await captureAndAnalyzePcScreen(env, chatId, question);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, res.ok ? `🖥️ *تحليل شاشة الحاسوب:*\n${res.analysis}` : `❌ ${res.output}`);
      return;
    }
    if (userText.startsWith("/pc")) {
      const userRequest = userText.replace(/^\/pc\s*/i, "").trim();
      const tunnelUrl = await getPcTunnelUrl(env);
      if (!tunnelUrl) { await sendTelegram(env.TELEGRAM_TOKEN, chatId, "❌ لم يتم تعيين رابط الحاسوب بعد."); return; }
      const plan = await translateToPCAction(env.GEMINI_API_KEY, userRequest);
      if (plan.error) { await sendTelegram(env.TELEGRAM_TOKEN, chatId, `❌ ${plan.error}`); return; }
      const pcReply = await callLocalPC(tunnelUrl, plan, env);
      const label = plan.type === "browser" ? `🌐 المتصفح (${plan.url})` : `💻 الأمر: ${plan.command}`;
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `${label}\n\n\`\`\`\n${pcReply}\n\`\`\``);
      return;
    }
    if (userText.startsWith("/groq")) {
      const prompt = userText.replace(/^\/groq\s*/i, "").trim();
      const groqReply = await callGroq(env.GROQ_API_KEY, prompt);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, `⚡ *Groq:*\n${groqReply}`);
      return;
    }
    if (userText.startsWith("/council") || userText.startsWith("/build")) {
      const isCouncil = userText.startsWith("/council");
      let prompt = userText.replace(/^\/(council|build)\s*/i, "").trim();
      let mode = isCouncil ? "council" : "council";
      if (!isCouncil && /^fast\s+/i.test(prompt)) {
        mode = "fast";
        prompt = prompt.replace(/^fast\s+/i, "").trim();
      }
      const ghRes = await triggerGitHubAgents(env.GITHUB_TOKEN, prompt, chatId, mode);
      await sendTelegram(env.TELEGRAM_TOKEN, chatId, ghRes.ok ? `⚙️ تم إطلاق (${mode}) على GitHub Actions...` : `❌ تعذّر التشغيل (${ghRes.status})`);
      return;
    }

    const saved = await env.MEMORY.get(memoryKey, { type: "json" });
    const history = Array.isArray(saved) ? saved : [];
    history.push({ role: "user", parts: [{ text: userText }] });
    const tempContents = [...history];
    let skipSavingHistory = false;
    let geminiData = null;

    for (let step = 0; step < 5; step++) {
      geminiData = await callGemini(env.GEMINI_API_KEY, tempContents);
      const candidate = geminiData?.candidates?.[0]?.content;
      const functionCallParts = candidate?.parts?.filter((p) => p.functionCall) || [];
      if (functionCallParts.length === 0) break;
      const responseParts = [];
      for (const part of functionCallParts) {
        const { name, args } = part.functionCall;
        if (name === "clear_memory") skipSavingHistory = true;
        const toolResult = await executeTool(name, args || {}, env, chatId);
        responseParts.push({ functionResponse: { name, response: { result: toolResult } } });
      }
      tempContents.push({ role: "model", parts: candidate.parts });
      tempContents.push({ role: "user", parts: responseParts });
    }

    const finalParts = geminiData?.candidates?.[0]?.content?.parts || [];
    const modelText = finalParts.filter((p) => p.text).map((p) => p.text).join("\n").trim();
    const replyText = modelText || (geminiData?.error?.message ? `خطأ من Gemini: ${geminiData.error.message}` : "تم تنفيذ الخطوات المطلوبة.");
    if (modelText && !skipSavingHistory) {
      history.push({ role: "model", parts: [{ text: modelText }] });
      await env.MEMORY.put(memoryKey, JSON.stringify(history.slice(-20)));
    }
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, replyText);
  } catch (error) {
    await sendTelegram(env.TELEGRAM_TOKEN, chatId, `حدث خطأ تقني: ${error.message}`);
  }
}

async function triggerPhoneWebhook(params, env) {
  const baseWebhook = (await env.MEMORY.get("phone_webhook_url")) || env.PHONE_WEBHOOK_URL || "";
  if (!baseWebhook || !isValidHttpsUrl(baseWebhook)) return { ok: false, message: "لم يتم ربط رابط MacroDroid Webhook بعد." };
  const cmd = String(params.cmd || "screen").trim().toLowerCase();
  if (cmd === "screen" && params.question) await env.MEMORY.put("phone_pending_prompt", String(params.question).trim(), { expirationTtl: 120 });
  if (cmd === "file" && params.name) await env.MEMORY.put("phone_pending_file", String(params.name).trim(), { expirationTtl: 120 });
  const hookUrl = new URL(baseWebhook);
  hookUrl.searchParams.set("cmd", cmd);
  if (cmd === "open" && params.app) hookUrl.searchParams.set("app", String(params.app).trim().toLowerCase());
  if (cmd === "url" && params.link) hookUrl.searchParams.set("link", String(params.link).trim());
  if (cmd === "file" && params.name) hookUrl.searchParams.set("name", String(params.name).trim());
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const res = await fetch(hookUrl.toString(), { method: "GET", signal: controller.signal });
    if (!res.ok) return { ok: false, message: `رفض Webhook الطلب (كود ${res.status}).` };
    return { ok: true, message: `تم إرسال الأمر (${cmd}) إلى هاتف Poco F7 بنجاح.` };
  } finally {
    clearTimeout(timer);
  }
}

async function captureAndAnalyzePcScreen(env, chatId, question) {
  const tunnelUrl = await getPcTunnelUrl(env);
  if (!tunnelUrl) return { ok: false, output: "لا يوجد رابط حاسوب مسجل بعد." };
  const data = await callLocalPCFull(tunnelUrl, { type: "screenshot" }, env);
  if (!data.ok || !data.image_base64) return { ok: false, output: data.output || "تعذر التقاط شاشة الحاسوب." };
  await sendTelegramPhoto(env.TELEGRAM_TOKEN, chatId, data.image_base64, data.mime_type || "image/jpeg", "🖥️ لقطة شاشة الحاسوب").catch(() => {});
  const analysis = await analyzeImageWithGemini(env.GEMINI_API_KEY, data.image_base64, data.mime_type || "image/jpeg", question || "صِف ما يظهر على شاشة الحاسوب بدقة واختصار.");
  return { ok: true, analysis };
}

async function executeTool(name, args, env, chatId) {
  try {
    switch (name) {
      case "web_search": return await callTavily(env.TAVILY_API_KEY, args.query || "");
      case "search_drive":
      case "search_gmail":
      case "send_email":
      case "get_calendar_events":
      case "add_calendar_event":
        return await callGoogleScript(env.GOOGLE_SCRIPT_URL, name, args, env);
      case "check_pc_status": return await pingLocalPC(env);
      case "see_pc_screen": return await captureAndAnalyzePcScreen(env, chatId, args.question || "");
      case "run_pc_shell": {
        const tunnelUrl = await getPcTunnelUrl(env);
        if (!tunnelUrl) return { ok: false, output: "لا يوجد رابط حاسوب مسجل بعد." };
        return { ok: true, command: args.command || "", output: await callLocalPC(tunnelUrl, { type: "shell", command: args.command || "" }, env) };
      }
      case "run_pc_browser": {
        const tunnelUrl = await getPcTunnelUrl(env);
        if (!tunnelUrl) return { ok: false, output: "لا يوجد رابط حاسوب مسجل بعد." };
        return { ok: true, url: args.url || "", output: await callLocalPC(tunnelUrl, { type: "browser", url: args.url || "", action: args.action === "open" ? "open" : "read" }, env) };
      }
      case "set_pc_url": {
        const u = String(args.url || "").trim().replace(/\/$/, "");
        if (!isValidHttpsUrl(u)) return { ok: false, message: "الرابط يجب أن يبدأ بـ https://" };
        await env.MEMORY.put("pc_tunnel_url", u);
        return { ok: true, message: `تم حفظ رابط الحاسوب: ${u}` };
      }
      case "set_phone_webhook": {
        const u = String(args.url || "").trim();
        if (!isValidHttpsUrl(u)) return { ok: false, message: "الرابط يجب أن يبدأ بـ https://" };
        await env.MEMORY.put("phone_webhook_url", u);
        return { ok: true, message: `تم حفظ رابط الهاتف: ${u}` };
      }
      case "trigger_phone_action": return await triggerPhoneWebhook({ cmd: args.cmd || "screen", app: args.app || "", link: args.link || "", name: args.name || "", question: args.question || "" }, env);
      case "build_app": {
        const ghRes = await triggerGitHubAgents(env.GITHUB_TOKEN, String(args.prompt || "").trim(), chatId, args.mode || "council");
        return ghRes.ok ? { ok: true, message: "تم الإطلاق بنجاح." } : { ok: false, status: ghRes.status, error: await ghRes.text() };
      }
      case "produce_pptx_tiktok": return await triggerPptxFactory(env, args || {});
      case "create_test_tiktok_order": return await handleTikTokOrderIntake(args || {}, env, null);
      case "get_tiktok_order": {
        const id = String(args.order_id || (await env.MEMORY.get("last_tiktok_order_id")) || "").trim().toUpperCase();
        if (!id) return { ok: false, error: "لا يوجد طلب مسجل." };
        const order = await env.MEMORY.get(`tiktok_order:${id}`, { type: "json" });
        return order ? { ok: true, order } : { ok: false, error: `الطلب ${id} غير موجود.` };
      }
      case "confirm_tiktok_order_payment": {
        const id = String(args.order_id || (await env.MEMORY.get("last_tiktok_order_id")) || "").trim().toUpperCase();
        if (!id) return { ok: false, error: "لا يوجد طلب لتأكيد دفعه." };
        const key = `tiktok_order:${id}`;
        const order = await env.MEMORY.get(key, { type: "json" });
        if (!order) return { ok: false, error: `الطلب ${id} غير موجود.` };
        order.status = "paid_processing";
        order.paid_at = new Date().toISOString();
        await env.MEMORY.put(key, JSON.stringify(order));
        const r = await triggerPptxFactory(env, {
          mode: "produce",
          topic: order.topic,
          lang: order.language,
          pages: String(order.pages || 10),
          style: order.style || "",
          outline: typeof order.outline === "string" ? order.outline : "",
          client: order.email || order.client_handle,
          paid: "true",
          order_id: id,
        });
        return r.ok ? { ok: true, order_id: id, status: "paid_processing" } : { ok: false, order_id: id, error: r.error };
      }
      case "deliver_tiktok_order": return await handleOrderDelivery(args || {}, env, null);
      case "run_autonomous_team": return await triggerAutonomousTeam(env, args || {}, chatId);
      case "get_github_status": return await getGitHubStatus(env);
      case "read_project_file": return await readProjectFile(env, args.path || "");
      case "ask_groq": return await callGroq(env.GROQ_API_KEY, args.prompt || "");
      case "clear_memory": await env.MEMORY.delete(`chat_${chatId}`); return { ok: true, message: "تم مسح ذاكرة المحادثة." };
      default: return { error: `أداة غير معروفة: ${name}` };
    }
  } catch (error) {
    return { error: error.message };
  }
}

async function getPcTunnelUrl(env) {
  return (await env.MEMORY.get("pc_tunnel_url")) || env.PC_TUNNEL_URL || "";
}

async function pingLocalPC(env) {
  const pcSecret = getPcSecret(env);
  if (!pcSecret) return { online: false, message: "⚠️ متغير PC_SECRET غير مضبوط." };
  const tunnelUrl = await getPcTunnelUrl(env);
  if (!tunnelUrl) return { online: false, message: "🔴 الحاسوب غير متصل." };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    const res = await fetch(tunnelUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ secret: pcSecret, type: "ping" }), signal: controller.signal });
    if (res.ok) return { online: true, message: "🟢 حاسوبك مشتعل ومتصل الآن وجاهز للأوامر!" };
    return { online: false, message: `🔴 تعذر الوصول للحاسوب — HTTP ${res.status}` };
  } catch (err) {
    return { online: false, message: `🔴 فشل الاتصال — ${err.message}` };
  } finally {
    clearTimeout(timer);
  }
}

async function translateToPCAction(apiKey, userRequest) {
  const data = await postGeminiWithFallback(apiKey, {
    systemInstruction: { parts: [{ text: 'حوّل طلب المستخدم إلى JSON فقط: {"type":"shell","command":"..."} أو {"type":"browser","url":"https://...","action":"read"}.' }] },
    contents: [{ role: "user", parts: [{ text: userRequest }] }],
    generationConfig: { responseMimeType: "application/json" },
  });
  try { return JSON.parse(data?.candidates?.[0]?.content?.parts?.[0]?.text); } catch { return { error: "تعذر فهم الأمر المطلوب." }; }
}

async function callLocalPCFull(tunnelUrl, payload, env) {
  const pcSecret = getPcSecret(env);
  if (!pcSecret) return { ok: false, output: "متغير PC_SECRET غير مضبوط." };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 35000);
  try {
    const res = await fetch(tunnelUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ secret: pcSecret, ...payload }), signal: controller.signal });
    if (!res.ok) return { ok: false, output: `تعذر الاتصال بالحاسوب (كود ${res.status}).` };
    const data = await res.json();
    return { ok: true, output: data.output || "تم التنفيذ.", image_base64: data.image_base64 || null, mime_type: data.mime_type || "image/jpeg" };
  } catch (error) {
    return { ok: false, output: `تعذر الاتصال بالحاسوب: ${error.message}` };
  } finally {
    clearTimeout(timer);
  }
}

async function callLocalPC(tunnelUrl, payload, env) {
  return (await callLocalPCFull(tunnelUrl, payload, env)).output;
}

async function callGroq(apiKey, prompt) {
  const modelsRes = await fetch("https://api.groq.com/openai/v1/models", { headers: { Authorization: `Bearer ${apiKey}` } });
  const modelsData = await modelsRes.json();
  const chatModels = (modelsData?.data || []).map((m) => m.id).filter((id) => !/whisper|tts|guard|embed|moderation/i.test(id));
  const selectedModel = chatModels.find((id) => /llama-4|llama-3\.3|qwen|deepseek/i.test(id)) || chatModels[0];
  if (!selectedModel) return "لم يتم العثور على نماذج محادثة متاحة في Groq.";
  const res = await fetch("https://api.groq.com/openai/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${apiKey}` },
    body: JSON.stringify({ model: selectedModel, messages: [{ role: "system", content: "أنت مساعد ذكي وسريع لهيثم." }, { role: "user", content: prompt }] }),
  });
  const data = await res.json();
  return data?.choices?.[0]?.message?.content ? `(${selectedModel})\n\n${data.choices[0].message.content}` : `خطأ من Groq: ${data?.error?.message || ""}`;
}

async function triggerGitHubAgents(token, prompt, chatId, mode = "council") {
  const cleanMode = String(mode || "council").trim().toLowerCase() === "fast" ? "fast" : "council";
  return fetch(`https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/build.yml/dispatches`, {
    method: "POST",
    headers: ghHeaders(token),
    body: JSON.stringify({ ref: "main", inputs: { prompt, mode: cleanMode, chat_id: String(chatId) } }),
  });
}

async function triggerPptxFactory(env, args) {
  if (!env.GITHUB_TOKEN) return { ok: false, error: "متغير GITHUB_TOKEN غير مضبوط في Cloudflare." };
  const wfFile = String(env.PPTX_WORKFLOW_FILE || "tiktok_pptx_factory.yml").trim();
  const inputs = {
    mode: String(args.mode || "produce"),
    topic: String(args.topic || ""),
    lang: String(args.lang || ""),
    pages: String(args.pages || "10"),
    style: String(args.style || ""),
    outline: String(args.outline || ""),
    client: String(args.client || ""),
    paid: String(args.paid || "false"),
    order_id: String(args.order_id || ""),
  };
  if (args.template) inputs.template = String(args.template);
  const res = await fetch(`https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/${wfFile}/dispatches`, {
    method: "POST",
    headers: ghHeaders(env.GITHUB_TOKEN),
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (!res.ok) return { ok: false, status: res.status, error: `HTTP ${res.status}: ${(await res.text()).slice(0, 250)}` };
  return { ok: true, workflow: wfFile, mode: inputs.mode };
}

async function triggerAutonomousTeam(env, args, chatId) {
  if (!env.GITHUB_TOKEN) return { ok: false, error: "متغير GITHUB_TOKEN غير مضبوط." };
  const action = String(args.action || "resume").trim().toLowerCase();
  const safeAction = new Set(["start", "resume", "approve", "status"]).has(action) ? action : "resume";
  const inputs = { action: safeAction, goal: String(args.goal || ""), project_slug: String(args.project_slug || ""), user_reply: String(args.user_reply || ""), max_steps: String(args.max_steps || "20"), chat_id: String(chatId || "") };
  const res = await fetch(`https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/team.yml/dispatches`, {
    method: "POST",
    headers: ghHeaders(env.GITHUB_TOKEN),
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (!res.ok) return { ok: false, status: res.status, error: (await res.text()).slice(0, 400) };
  return { ok: true, workflow: "team.yml", action: safeAction };
}

async function getGitHubStatus(env) {
  if (!env.GITHUB_TOKEN) return { ok: false, error: "متغير GITHUB_TOKEN غير مضبوط." };
  const headers = ghHeaders(env.GITHUB_TOKEN);
  const [runsRes, stateRes] = await Promise.all([
    fetch(`https://api.github.com/repos/${GITHUB_REPO}/actions/runs?per_page=5`, { headers }),
    fetch(`https://api.github.com/repos/${GITHUB_REPO}/contents/team_state.json`, { headers }),
  ]);
  if (!runsRes.ok) return { ok: false, error: `GitHub Runs HTTP ${runsRes.status}` };
  const runsData = await runsRes.json();
  const latest_runs = (runsData.workflow_runs || []).map((r) => ({ name: r.name, run_number: r.run_number, status: r.status, conclusion: r.conclusion, updated_at: r.updated_at, url: r.html_url }));
  let team_state = null;
  if (stateRes.ok) {
    const fileData = await stateRes.json();
    if (fileData.content) {
      const decoded = decodeBase64Utf8(fileData.content);
      try { team_state = JSON.parse(decoded); } catch { team_state = { raw: decoded.slice(0, 500) }; }
    }
  }
  return { ok: true, repo: GITHUB_REPO, latest_runs, team_state };
}

async function readProjectFile(env, relPath) {
  if (!env.GITHUB_TOKEN) return { ok: false, error: "متغير GITHUB_TOKEN غير مضبوط." };
  const clean = String(relPath || "").trim().replace(/^\/+/, "").replace(/^projects\/?/, "");
  if (clean.includes("..")) return { ok: false, error: "مسار ملف غير صالح." };
  const encodedPath = clean ? clean.split("/").filter(Boolean).map(encodeURIComponent).join("/") : "";
  const apiUrl = encodedPath ? `https://api.github.com/repos/${GITHUB_REPO}/contents/projects/${encodedPath}` : `https://api.github.com/repos/${GITHUB_REPO}/contents/projects`;
  const res = await fetch(apiUrl, { headers: ghHeaders(env.GITHUB_TOKEN) });
  if (!res.ok) return { ok: false, status: res.status, error: "الملف أو المجلد غير موجود." };
  const data = await res.json();
  if (Array.isArray(data)) return { ok: true, type: "directory", path: `projects/${clean}`, items: data.map((item) => ({ name: item.name, type: item.type, path: item.path })) };
  return { ok: true, type: "file", path: data.path, content: (data.content ? decodeBase64Utf8(data.content) : "").slice(0, 3500) };
}

async function postGeminiWithFallback(apiKey, payload) {
  const base = "https://generativelanguage.googleapis.com/v1beta";
  const primaryModel = "models/gemini-3.5-flash-lite";
  const body = JSON.stringify(payload);
  const headers = { "Content-Type": "application/json", "x-goog-api-key": apiKey };
  let lastData = {};
  const tryModel = async (modelName, retries) => {
    for (let i = 0; i < retries; i++) {
      let res, data = {};
      try {
        res = await fetch(`${base}/${modelName}:generateContent`, { method: "POST", headers, body });
        try { data = await res.json(); } catch { data = { error: { message: `HTTP ${res.status}` } }; }
      } catch (err) {
        lastData = { error: { message: err.message } };
        if (i < retries - 1) await new Promise((r) => setTimeout(r, 1000));
        continue;
      }
      if (res.ok) return { ok: true, data };
      lastData = data;
      if (!(res.status === 503 || res.status === 429 || /high demand|overloaded|unavailable/i.test(data?.error?.message || ""))) return { ok: false, fatal: true, data };
      if (i < retries - 1) await new Promise((r) => setTimeout(r, 1000));
    }
    return { ok: false, fatal: false, data: lastData };
  };
  const first = await tryModel(primaryModel, 2);
  if (first.ok || first.fatal) return first.data;
  try {
    const listRes = await fetch(`${base}/models`, { headers });
    if (listRes.ok) {
      const listData = await listRes.json();
      const candidates = (listData?.models || [])
        .filter((m) => m.name && !m.name.startsWith(primaryModel) && Array.isArray(m.supportedGenerationMethods) && m.supportedGenerationMethods.includes("generateContent") && /flash/i.test(m.name) && !/tts|image|audio|embedding|robotics|computer-use|live/i.test(m.name))
        .map((m) => m.name)
        .slice(0, 3);
      for (const modelName of candidates) {
        const attempt = await tryModel(modelName, 1);
        if (attempt.ok) return attempt.data;
      }
    }
  } catch {}
  return lastData;
}

async function callGemini(apiKey, contents) {
  const nowAlgeria = new Date().toLocaleString("en-CA", { timeZone: "Africa/Algiers", hour12: false });
  return postGeminiWithFallback(apiKey, {
    systemInstruction: {
      parts: [{
        text: `أنت المساعد الشخصي الذكي لهيثم. التوقيت الحالي في الجزائر (UTC+1) هو: ${nowAlgeria}.
أنت مرتبط سحابياً مباشرة بمستودع GitHub (${GITHUB_REPO}) عبر أدواتك. أجب باختصار ووضوح وبنفس لغة المستخدم.`,
      }],
    },
    contents,
    tools: TOOLS,
  });
}

async function analyzeImageWithGemini(apiKey, base64Data, mimeType, prompt) {
  const data = await postGeminiWithFallback(apiKey, { contents: [{ role: "user", parts: [{ text: prompt }, { inlineData: { mimeType: mimeType || "image/jpeg", data: base64Data } }] }] });
  return data?.candidates?.[0]?.content?.parts?.filter((p) => p.text).map((p) => p.text).join("\n").trim() || "تعذر تحليل الصورة.";
}

async function callTavily(apiKey, query) {
  const res = await fetch("https://api.tavily.com/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ api_key: apiKey, query, search_depth: "basic", max_results: 5, include_answer: true }) });
  return res.json();
}

async function callGoogleScript(scriptUrl, action, args, env) {
  const googleSecret = getGoogleSecret(env);
  if (!googleSecret) return { error: "متغير GOOGLE_SECRET غير مضبوط." };
  const res = await fetch(scriptUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ secret: googleSecret, action, ...(args || {}) }) });
  return res.json();
}

async function downloadTelegramFile(token, fileId) {
  const metaRes = await fetch(`https://api.telegram.org/bot${token}/getFile?file_id=${encodeURIComponent(fileId)}`);
  const meta = await metaRes.json();
  const filePath = meta?.result?.file_path;
  if (!meta?.ok || !filePath) throw new Error("تعذر جلب مسار الصورة من تيليغرام.");
  const fileRes = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`);
  if (!fileRes.ok) throw new Error("تعذر تنزيل الصورة من تيليغرام.");
  return { base64: arrayBufferToBase64(await fileRes.arrayBuffer()), mimeType: filePath.toLowerCase().endsWith(".png") ? "image/png" : "image/jpeg" };
}

async function sendTelegramPhoto(token, chatId, base64Data, mimeType, caption, replyMarkup = null) {
  const binaryStr = atob(base64Data);
  const bytes = new Uint8Array(binaryStr.length);
  for (let i = 0; i < binaryStr.length; i++) bytes[i] = binaryStr.charCodeAt(i);
  const ext = mimeType === "image/png" ? "png" : mimeType === "image/webp" ? "webp" : "jpg";
  const form = new FormData();
  form.append("chat_id", String(chatId));
  form.append("photo", new Blob([bytes], { type: mimeType || "image/jpeg" }), `receipt.${ext}`);
  if (caption) form.append("caption", caption.slice(0, 1000));
  if (replyMarkup) form.append("reply_markup", JSON.stringify(replyMarkup));
  const res = await fetch(`https://api.telegram.org/bot${token}/sendPhoto`, { method: "POST", body: form });
  return res.ok;
}

async function answerCallbackQuery(token, callbackQueryId, text) {
  await fetch(`https://api.telegram.org/bot${token}/answerCallbackQuery`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ callback_query_id: callbackQueryId, text }),
  });
}

async function sendTelegramDocument(token, chatId, arrayBuffer, mimeType, fileName, caption) {
  const form = new FormData();
  form.append("chat_id", String(chatId));
  form.append("document", new Blob([arrayBuffer], { type: mimeType || "application/octet-stream" }), fileName || "file_from_phone");
  if (caption) form.append("caption", caption.slice(0, 1000));
  const res = await fetch(`https://api.telegram.org/bot${token}/sendDocument`, { method: "POST", body: form });
  return res.ok;
}

async function sendTelegram(token, chatId, text) {
  const url = `https://api.telegram.org/bot${token}/sendMessage`;
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ chat_id: chatId, text, parse_mode: "Markdown" }) });
  if (!res.ok) {
    await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ chat_id: chatId, text }) });
  }
}
