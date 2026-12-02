import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.math.BigDecimal;
import java.time.Instant;

/** Identical reference transformation used by the importable Talend tJava job. */
public class FlightReferenceETL {
    public static void main(String[] args) throws Exception {
        if(args.length!=2) throw new IllegalArgumentException("reference_dir output_dir required");
        run(args[0],args[1]);
    }
    public static void run(String referenceDir, String outputDir) throws Exception {
        Path source=Paths.get(referenceDir), output=Paths.get(outputDir);
        List<String> input=Files.readAllLines(source.resolve("booking.csv"),StandardCharsets.UTF_8);
        String header="booking_id,passenger_id,flight_id,ticket_id,payment_id,booking_timestamp,booking_status,fare_amount,currency";
        if(input.isEmpty() || !input.get(0).replace("\uFEFF","").trim().equals(header))
            throw new IllegalArgumentException("Unexpected booking CSV contract");
        String[] files={"passenger.csv","flight.csv","ticket.csv","payment.csv"};
        List<Set<String>> foreignKeys=new ArrayList<>();
        for(String file:files) {
            Set<String> values=new HashSet<>();
            List<String> lines=Files.readAllLines(source.resolve(file),StandardCharsets.UTF_8);
            for(int i=1;i<lines.size();i++) if(!lines.get(i).trim().isEmpty()) values.add(lines.get(i).split(",",-1)[0].trim());
            foreignKeys.add(values);
        }
        List<String> result=new ArrayList<>();result.add(header);
        Set<String> bookings=new HashSet<>();
        for(int i=1;i<input.size();i++) {
            if(input.get(i).trim().isEmpty()) continue;
            // The reference input is explicitly an unquoted, nine-column CSV contract.
            if(input.get(i).contains("\"")) throw new IllegalArgumentException("Quoted fields are not supported by the reference contract");
            String[] row=input.get(i).split(",",-1);
            if(row.length!=9) throw new IllegalArgumentException("Expected 9 fields at line "+(i+1));
            for(int c=0;c<row.length;c++) row[c]=row[c].trim();
            if(Long.parseLong(row[0])<=0 || !bookings.add(row[0])) throw new IllegalArgumentException("Duplicate or invalid booking ID");
            for(int c=1;c<=4;c++) if(!foreignKeys.get(c-1).contains(row[c])) throw new IllegalArgumentException("Orphan key "+row[c]);
            Instant.parse(row[5]);
            if(!Arrays.asList("Booked","Confirmed","Pending","Cancelled").contains(row[6])) throw new IllegalArgumentException("Unknown status");
            BigDecimal amount=new BigDecimal(row[7]).setScale(2,java.math.RoundingMode.UNNECESSARY);
            if(amount.signum()<0) throw new IllegalArgumentException("Negative fare");
            row[7]=amount.toPlainString();row[8]=row[8].toUpperCase(Locale.ROOT);
            if(!row[8].equals("EGP")) throw new IllegalArgumentException("Mixed currency requires explicit conversion");
            result.add(String.join(",",row));
        }
        if(result.size()==1) throw new IllegalArgumentException("No booking records");
        Files.createDirectories(output);
        Path temp=output.resolve("booking_prepared.csv.tmp");
        Files.write(temp,result,StandardCharsets.UTF_8);
        Files.move(temp,output.resolve("booking_prepared.csv"),StandardCopyOption.REPLACE_EXISTING);
        String audit="{\"accepted\":"+(result.size()-1)+",\"rejected\":0,\"engine\":\"Java reference transformation\",\"generated_at\":\""+Instant.now()+"\"}";
        Files.write(output.resolve("reference_etl_audit.json"),audit.getBytes(StandardCharsets.UTF_8));
        System.out.println("VERIFIED reference ETL: "+(result.size()-1)+" unique bookings with valid foreign keys");
    }
}
